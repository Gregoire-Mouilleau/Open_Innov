# TechFarm — Service IA

Service Python (FastAPI, scikit-learn, PyTorch) qui ajoute quatre briques d'intelligence artificielle à TechFarm :

| Modèle | Ce qu'il fait | Technique | Où va le résultat |
|---|---|---|---|
| **Prévision d'irrigation** (`irrigation_predictor_v1`) | Prédit l'humidité du sol dans 24 h si l'on n'irrigue pas, la compare à la plage idéale de la culture et recommande : irriguer (mm et m³), attendre la pluie ou ne rien faire | `HistGradientBoostingRegressor` + règles agronomiques | table `prediction_ia` |
| **Détection d'anomalies** (`anomaly_detector_v1`) | Repère les capteurs défectueux ou les données suspectes : valeur impossible, capteur figé, capteur muet, pic ou chute inhabituels (y compris des données falsifiées, côté cybersécurité OT) | Règles + `IsolationForest` (non supervisé), un modèle par type de capteur | table `alerte` (`type = 'anomalie'`) et `mesure.qualite = 0` |
| **Maladies par photo** (`maladie_mobilenet_v1`) | Reconnaît sur une photo de feuille 21 cas (maïs, vigne, pomme de terre, tomate — sains ou malades : mildiou, rouille, black-rot…) et donne un conseil | Réseau de neurones convolutif **MobileNetV3-Small** (PyTorch), entraîné sur PlantVillage | réponse de `POST /maladie` + table `alerte` (`type = 'maladie'`) |
| **Assistant** (`/assistant`) | Explique l'état d'une parcelle en langage simple et répond aux questions de l'agriculteur | Grand modèle de langage (**Claude**, via l'API Anthropic) nourri des données de la parcelle ; résumé par règles si pas de clé API | réponse de `GET /assistant/{id}` |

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
| POST | `/maladie` (multipart : `photo`, `parcelle_id` optionnel) | Diagnostic d'une photo de feuille ; crée une alerte si malade et `parcelle_id` fourni |
| GET | `/assistant/{parcelle_id}?question=` | Explication en langage simple / réponse à une question |

Côté Next.js :
- `GET /api/predictions` : dernière prévision par parcelle de l'utilisateur. Options : `?parcelle_id=`, `?type=irrigation`, `?historique=true`.
- `POST /api/predictions` : relance le service IA (admin uniquement).
- `POST /api/maladies` : envoie une photo (`multipart/form-data`, champs `photo` et `parcelle_id`).
- `GET /api/assistant?parcelle_id=3&question=Je dois arroser ?` : réponse de l'assistant.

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

## Modèle maladies : données et entraînement

Le modèle livré (`weights/maladie_mobilenet_v1.pt`, ≈ 6 Mo) a été entraîné sur un échantillon de **3 312 photos** du jeu public [PlantVillage](https://github.com/spMohanty/PlantVillage-Dataset) (licence CC BY-SA 3.0), 21 classes, 128 × 128 pixels, **sans** poids ImageNet (pas d'accès Internet pendant l'entraînement). Sa précision sur les photos de validation est indiquée par `GET /health` (`maladie_model.precision_validation`).

Pour un modèle plus précis, ré-entraînez avec plus d'images et le transfer learning ImageNet (ordinateur connecté à Internet, ~20–40 min sur CPU) :
```bash
cd ai_service
python -m scripts.download_plantvillage --par-classe 400
python -m scripts.train_maladies --data data/plantvillage/raw/color --epochs 8 --taille 160
```
⚠️ PlantVillage = photos de feuilles isolées sur fond uni. Sur des photos prises au champ (fond chargé, plusieurs feuilles), la précision baisse : le service répond « diagnostic incertain » sous 60 % de confiance.

Tester avec une photo :
```bash
curl -F "photo=@feuille.jpg" http://localhost:8000/maladie
```

## Assistant : activer le LLM

Sans configuration, l'assistant rédige un résumé par règles. Pour des réponses rédigées et les questions libres, ajoutez une clé API Anthropic dans `backend_next/.env` :
```
ANTHROPIC_API_KEY=sk-ant-...
AI_LLM_MODEL=claude-haiku-5-5
```
Le LLM ne reçoit que les données de la parcelle (mesures, conseil d'irrigation, alertes) et a pour consigne de ne rien inventer.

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
- Ré-entraîner le modèle maladies avec plus d'images, le transfer learning ImageNet et des photos prises au champ.
- Bouton « Photographier une feuille » dans l'app mobile, branché sur `POST /api/maladies`.
- Pilotage automatique de la pompe à partir de l'action `irriguer`.
