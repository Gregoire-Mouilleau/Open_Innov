# TechFarm — Service IA

Service Python (FastAPI + scikit-learn) qui ajoute deux briques d'intelligence artificielle à TechFarm :

| Modèle | Ce qu'il fait | Technique | Où va le résultat |
|---|---|---|---|
| **Prévision d'irrigation** (`irrigation_predictor_v1`) | Prédit l'humidité du sol dans 24 h si l'on n'irrigue pas, la compare à la plage idéale de la culture et recommande : irriguer (mm et m³), attendre la pluie ou ne rien faire | `HistGradientBoostingRegressor` + règles agronomiques | table `prediction_ia` |
| **Détection d'anomalies** (`anomaly_detector_v1`) | Repère les capteurs défectueux ou les données suspectes : valeur impossible, capteur figé, capteur muet, pic ou chute inhabituels (y compris des données falsifiées, côté cybersécurité OT) | Règles + `IsolationForest` (non supervisé), un modèle par type de capteur | table `alerte` (`type = 'anomalie'`) et `mesure.qualite = 0` |

```
Capteurs IoT ──► mesure (TimescaleDB) ──► ai_service ──► prediction_ia / alerte ──► /api/predictions, /api/alertes ──► app mobile
                     open-meteo (prévisions pluie / ET0) ──┘
```

## Lancer le service

**Avec Docker (recommandé)** : le service `ai` est dans `docker-compose.dev.yml`.
```bash
docker compose -f docker-compose.dev.yml up -d --build
curl http://localhost:8000/health
```

**En local (pour développer)** :
```bash
cd ai_service
pip install -r requirements.txt
export DATABASE_URL=postgresql://techfarm:MOT_DE_PASSE@localhost:5432/techfarm
uvicorn app.main:app --reload --port 8000
```
La doc interactive de l'API (Swagger) est sur http://localhost:8000/docs.

Au premier démarrage, le service crée la table `prediction_ia`, entraîne le modèle d'irrigation (environ 15 s), puis lance l'analyse toutes les `AI_RUN_INTERVAL_MIN` minutes (60 par défaut).

## Endpoints

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/health` | État du service + métriques du modèle |
| POST | `/run` | Irrigation + anomalies, résultats enregistrés en BDD |
| POST | `/run/irrigation?parcelle_id=` | Prévisions d'irrigation seules |
| POST | `/run/anomalies` | Détection d'anomalies seule |
| GET | `/irrigation/{parcelle_id}` | Prévision à la volée (sans enregistrer) |
| POST | `/train/irrigation?source=simulation\|db` | Ré-entraîne le modèle |

Côté Next.js :
- `GET /api/predictions` : dernière prévision par parcelle de l'utilisateur. Options : `?parcelle_id=`, `?type=irrigation`, `?historique=true`.
- `POST /api/predictions` : relance le service IA (admin uniquement).

Exemple de réponse :
```json
{
  "parcelle_nom": "P1", "culture_type": "Maïs",
  "valeur_actuelle": 46.4, "valeur_predite": 45.9, "marge_erreur": 1.3,
  "action": "irriguer",
  "recommandation": "Le sol passera à ~46 % d'ici 24 h (seuil 50 %). Irriguez environ 30 mm (≈ 1500 m³ pour 5 ha), de préférence tôt le matin."
}
```

## D'où viennent les données d'entraînement ?

Les mesures du seed sont aléatoires : elles ne suivent aucune physique, donc un modèle entraîné dessus n'apprendrait rien. Le modèle d'irrigation est donc **pré-entraîné sur un simulateur de bilan hydrique** (`app/simulation.py`). Ce simulateur reproduit la météo, la pluie, l'évapotranspiration (Hargreaves), le drainage, les irrigations et le bruit des capteurs.

Résultats sur des parcelles simulées jamais vues pendant l'entraînement :
- erreur moyenne de **0,85 point d'humidité** à 24 h ;
- soit **34 % de mieux** que la référence « demain = aujourd'hui ».

Quand les vrais capteurs Arduino auront accumulé quelques semaines de données, il suffira de ré-entraîner sur la BDD :
```bash
curl -X POST "http://localhost:8000/train/irrigation?source=db"
```

## Scripts de démo (soutenance)

```bash
cd ai_service
# 1. Remplace les 14 derniers jours de mesures (sol, température, air) par un historique réaliste
python -m scripts.load_demo_history --days 14
# 2. Injecte 3 anomalies : pic de température, capteur figé, valeur impossible
python -m scripts.inject_demo_anomalies
# 3. Lance l'analyse
curl -X POST http://localhost:8000/run
```
⚠️ `load_demo_history` supprime les mesures existantes de ces capteurs sur la période. Si vous lancez `npm run db:refresh` après, les 2 derniers jours redeviennent aléatoires.

## Configuration (variables d'environnement)

| Variable | Défaut | Rôle |
|---|---|---|
| `DATABASE_URL` ou `POSTGRES_*` | — | Connexion Postgres |
| `AI_RUN_INTERVAL_MIN` | `60` | Fréquence d'analyse automatique (`0` = désactivé) |
| `AI_IRRIGATION_TRAIN_SOURCE` | `simulation` | `simulation` ou `db` |
| `AI_ROOT_DEPTH_MM` | `300` | Profondeur racinaire pour convertir % → mm |
| `AI_ANOMALY_WINDOW_H` | `24` | Fenêtre analysée pour les anomalies |
| `AI_ANOMALY_HISTORY_DAYS` | `14` | Historique servant à apprendre le « normal » |
| `AI_ANOMALY_FLAG_MESURES` | `true` | Marquer les mesures anormales `qualite = 0` |
| `OPEN_METEO_BASE_URL` | `https://api.open-meteo.com/v1` | Prévisions météo (sans prévision, le service continue sans) |

## Tests

```bash
cd ai_service && python -m pytest tests
```

## Pistes suivantes
- Widget « Irrigation IA » dans l'app mobile, branché sur `GET /api/predictions`.
- Détection de maladies par image (caméras + photos MinIO), avec un MobileNet en transfer learning sur PlantVillage.
- Pilotage automatique de la pompe à partir de l'action `irriguer`.
