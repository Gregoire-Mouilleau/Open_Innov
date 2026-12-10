# TechFarm — Plateforme de monitoring agricole IoT

## Prérequis
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) >= 24
- [Node.js](https://nodejs.org/) >= 20
- Git

## Structure du projet
```
Open_Innov/
  backend_next/               ← Next.js 16 (API REST + Admin web)
    app/api/                  ← Routes API (auth, farms, parcelles, kits, mesures…)
    app/db/                   ← Scripts SQL (schéma + hypertable)
    lib/                      ← Auth JWT, clients DB (pg, mongo, minio)
    scripts/seed.ts           ← Seed BDD
    CLAUDE.md                 ← Mémoire session backend (Rudolph)
  mobile/                     ← Expo / React Native (terrain)
    src/screens/              ← Écrans auth + app + dashboard mobile/desktop
    src/services/api.js       ← Client API centralisé
    src/hooks/                ← useAuth, useDashboardData
    CLAUDE.md                 ← Mémoire session front (Grégoire)
    ROADMAP.md                ← Roadmap front
  doc/
    adr/                      ← Architecture Decision Records (ADR-0001 → 0005)
    journal/
      SESSION-LOG-back.md     ← Journal sessions backend (Rudolph)
      SESSION-LOG-front.md    ← Journal sessions front (Grégoire)
  docker-compose.dev.yml      ← Stack BDD locale (postgres, mongo, minio)
  ROADMAP.md                  ← Roadmap backend
  CLAUDE.md                   ← Mémoire session + règles de travail
```

## Installation

### 1. Cloner le repo
```bash
git clone <url> && cd Open_Innov
```

### 2. Variables d'environnement
```bash
# Backend
cp backend_next/.env.example backend_next/.env
# Éditer backend_next/.env et remplacer les CHANGE_ME

# Mobile
cp mobile/.env.example mobile/.env
# Vérifier EXPO_PUBLIC_API_URL=http://localhost:3000
```

### 3. Lancer la stack BDD
```bash
docker compose -f docker-compose.dev.yml up -d
```

### 4. Initialiser PostgreSQL

**Windows (PowerShell) :**
```powershell
# Activer TimescaleDB
docker exec techfarm_postgres_dev psql -U techfarm -d techfarm `
  -c "CREATE EXTENSION IF NOT EXISTS timescaledb;"

# Créer les tables
Get-Content "backend_next/app/db/db_PostGres.sql" | `
  docker exec -i techfarm_postgres_dev psql -U techfarm -d techfarm

# Créer la hypertable
docker exec techfarm_postgres_dev psql -U techfarm -d techfarm `
  -c "SELECT create_hypertable('mesure', 'time');"
```

**Mac / Linux :**
```bash
docker exec techfarm_postgres_dev psql -U techfarm -d techfarm \
  -c "CREATE EXTENSION IF NOT EXISTS timescaledb;"

docker exec -i techfarm_postgres_dev psql -U techfarm -d techfarm \
  < backend_next/app/db/db_PostGres.sql

docker exec techfarm_postgres_dev psql -U techfarm -d techfarm \
  -c "SELECT create_hypertable('mesure', 'time');"
```

### 5. Seed (données de test)
```bash
cd backend_next
npm install
npm run db:seed
```

## Services & ports

| Service | URL | Usage |
|---|---|---|
| Next.js | http://localhost:3000 | App + API + Admin |
| PostgreSQL | localhost:5432 | BDD relationnelle |
| MongoDB | localhost:27017 | Alertes + IA |
| MinIO API | http://localhost:9000 | Stockage fichiers S3 |
| MinIO Console | http://localhost:9001 | Interface web MinIO |
| SonarQube | http://localhost:9100 | Analyse qualité de code (audit) |

**Identifiants MinIO console** : `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD` dans `backend_next/.env`

## API — Auth

| Méthode | Endpoint | Description |
|---|---|---|
| POST | `/api/auth/register` | Inscription admin `{ email, password, first_name, last_name }` |
| POST | `/api/auth/register/employee` | Inscription employé — admin requis `{ email, password, first_name, last_name, company_id? }` |
| POST | `/api/auth/login` | Connexion `{ email, password }` |
| POST | `/api/auth/refresh` | Renouvellement access token (cookie refresh) |
| POST | `/api/auth/change-password` | Changement mot de passe (auth requis) `{ current_password, new_password }` |

## API — Météo

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/meteo` | Proxy open-meteo `?lat=XX&lng=XX&mode=daily\|hourly` |

Paramètres :
- `?lat` & `?lng` — coordonnées GPS (requis)
- `?mode=daily` (défaut) — prévisions 7 jours (min/max temp, précipitations, vent)
- `?mode=hourly` — prévisions heure par heure sur 48h (temp, précip, vent, humidité, nuages)

Réponse mise en cache 30 min côté Next.js.

## API — Photos

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/parcelles/[id]/photos` | Photos d'une parcelle (URLs signées MinIO, TTL 1h) |

## API — Mesures IoT

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/kits/[id]/mesures` | Mesures d'un kit |

Paramètres :
- `?mode=raw` (défaut) — dernières mesures brutes (max 500)
- `?mode=graph&interval=1 hour` — données agrégées pour graphiques (TimescaleDB `time_bucket`)
- `?from=ISO&to=ISO` — plage de dates (défaut : dernières 24h)
- `?capteur_id=X` — filtrer par capteur

## API — Kits

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/kits` | Liste des kits (filtre: `?parcelle_id=X`) |
| POST | `/api/kits` | Créer un kit `{ parcelle_id, nom?, modele?, date_installation? }` |
| GET | `/api/kits/[id]` | Détail kit + liste des capteurs |
| PUT | `/api/kits/[id]` | Modifier un kit (admin requis) |

## API — Parcelles

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/parcelles` | Liste des parcelles (filtre: `?farm_id=X`) |
| POST | `/api/parcelles` | Créer une parcelle `{ farm_id, nom, superficie_ha?, culture_type?, position_lat?, position_lng? }` |
| GET | `/api/parcelles/[id]` | Détail parcelle + liste des kits |
| DELETE | `/api/parcelles/[id]` | Supprimer une parcelle (admin requis) |

## API — Farms

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/farms` | Liste des fermes avec company (auth requis) |
| POST | `/api/farms` | Créer une ferme `{ nom, company_id, adresse?, code_postal?, country? }` |
| GET | `/api/farms/[id]` | Détail d'une ferme |
| PUT | `/api/farms/[id]` | Modifier une ferme (admin requis) |
| DELETE | `/api/farms/[id]` | Supprimer une ferme (admin requis) |

## API — Companies

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/companies` | Liste des companies (auth requis) |
| POST | `/api/companies` | Créer une company `{ nom, telephone?, code_postal?, country? }` |
| PUT | `/api/companies/[id]` | Modifier une company (admin requis) |
| DELETE | `/api/companies/[id]` | Supprimer une company (admin requis) |

## API — Users

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/users` | Liste des utilisateurs (admin requis) |
| GET | `/api/users/me` | Profil de l'utilisateur connecté |
| PUT | `/api/users/[id]` | Modifier un utilisateur (admin requis) |
| DELETE | `/api/users/[id]` | Supprimer un utilisateur (admin requis) |

## Tests

Tests unitaires backend avec **Vitest** (logique d'authentification & permissions).

```bash
cd backend_next
npm run test            # lance les tests
npm run test:coverage   # tests + rapport de couverture (génère coverage/lcov.info)
```

Le rapport `coverage/lcov.info` est consommé par SonarQube (couverture visible dans le dashboard).

## Analyse de code (SonarQube)

Stack d'audit qualité, découplée de l'application (compose dédié `docker-compose.sonar.yml`).

```bash
# 1. Démarrer le serveur (premier boot ~2 min, ~2-3 Go RAM)
docker compose -f docker-compose.sonar.yml up -d

# 2. Ouvrir http://localhost:9100 (admin/admin au 1er login, changement de mot de passe imposé)
#    Puis My Account > Security > générer un token

# 3. Lancer les analyses (remplacer <token>)
SONAR_TOKEN=<token> docker compose -f docker-compose.sonar.yml --profile scan run --rm scanner_backend
SONAR_TOKEN=<token> docker compose -f docker-compose.sonar.yml --profile scan run --rm scanner_mobile

# 4. Arrêter le serveur quand inutilisé (libère ~2-3 Go RAM)
docker compose -f docker-compose.sonar.yml stop
```

> Nécessite la dernière version community de SonarQube (analyseur TypeScript récent compatible `moduleResolution: bundler` de Next.js 16).

## Développement
```bash
# Backend
cd backend_next && npm run dev

# Mobile
cd mobile && npm start
```
