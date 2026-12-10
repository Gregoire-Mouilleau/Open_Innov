# Journal de sessions — TechFarm

Ordre antichronologique : la session la plus récente est toujours en haut.
Remplir en 5 min max à la fin de chaque session.

---

## Template (copier-coller en haut du fichier)

```
## AAAA-MM-JJ — Session N (Bloc X.Y — titre)
**Objectif visé :** [1 phrase]
**Fait :**
- 
- 
**Bloqué / pas fait :** [si applicable]
**Décision prise :** [lien ADR si créée]
**Prochain démarrage :** [exactement la 1re commande ou action à faire]
```

---

## 2026-06-18 — Session 4 (Prise de contexte front + Mise en place workflow Grégoire)

**Objectif visé :** Intégrer les avancées front de Grégoire et lui donner un workflow identique au backend.

**Fait :**
- Prise de contexte complète du projet (exploration `mobile/` — 45 fichiers JS, Blocs 1-4 partiellement faits)
- Renommage `SESSION-LOG.md` → `SESSION-LOG-back.md` (git mv, historique préservé)
- Création `doc/journal/SESSION-LOG-front.md` — journal Grégoire, Session 0 pré-remplie
- Création `mobile/CLAUDE.md` — workflow identique (plan numéroté, GO explicite, fin d'étape, procédure save-session documentée en texte)
- Création `mobile/ROADMAP.md` — 6 blocs inférés depuis le code existant
- Création `doc/adr/0005-decisions-front-expo.md` — 4 décisions front formalisées (breakpoint 820px, widgets draggables, i18n maison, AsyncStorage → SecureStore planifié)
- Mise à jour `CLAUDE.md` racine : blocs 1-4 passés à `[x]`, ADR-0005 ajouté, pointeur SESSION-LOG-back
- Mise à jour `README.md` : structure projet complète, `.env` mobile, endpoints manquants (alertes, capteurs, caméras, cultures, rôles, `/users/me`, `change-password`)

**Bloqué / pas fait :** Aucun blocage. Pas de développement fonctionnel — session orientée organisation et documentation.

**Décision prise :** Option B journaux séparés (SESSION-LOG-back / SESSION-LOG-front) pour éviter les conflits git en parallèle. ADR-0005 créé.

**Prochain démarrage :** Bloc 5 — CI/CD self-hosted runner (GitHub Actions + runner local, ADR-0002).

---

## 2026-06-15 — Session 3 (Vérification BDD + Documentation TimescaleDB)

**Objectif visé :** Tester et comprendre les données seedées dans TimescaleDB.

**Fait :**
- Vérification des services Docker (techfarm_postgres_dev, mongo, minio — tous healthy)
- Validation des seeds : 2 companies, 5 farms, 15 parcelles, 32 kits, 103 capteurs, 296 743 mesures, 32 récoltes, 5 photos
- Vérification hypertable `mesure` : 5 chunks × 7 jours, `time_bucket()` fonctionnel
- Explication détaillée du schéma PostgreSQL (rôle de chaque table métier + tables auth)
- Explication des concepts TimescaleDB : hypertable, chunks, chunk pruning, dimensions, `time_bucket`, `first()`/`last()`
- Ajout slide 4 dans `doc/presentation_stack.md` : 2 diagrammes Mermaid + tableau comparatif + speaker notes

**Bloqué / pas fait :** Aucun développement de fonctionnalité — session orientée compréhension et documentation.

**Décision prise :** Aucune nouvelle décision technique.

**Prochain démarrage :** Bloc 5 — CI/CD self-hosted runner (GitHub Actions + runner local).

---

## 2026-05-11 — Session 2 (Blocs 2→4 complets — Stack API + Auth + CRUD + IoT + Météo)

**Objectif visé :** Implémenter toute la couche API Next.js.

**Fait :**
- Bloc 2 : clients DB singleton (pg, mongoose, minio), route /api/health
- Bloc 3 : healthcheck MongoDB ajouté, 3 services healthy
- Bloc 4a : auth JWT jose — register, login, refresh, middleware verify, ADR-0004
- Bloc 4b : CRUD Users, Company, Farms avec requireAuth/isAdmin
- Bloc 4c : Parcelles, Kits, Mesures IoT (raw + graph TimescaleDB), Photos MinIO signées
- Bloc 4d : proxy météo open-meteo (daily/hourly, cache 30 min)
- first_name/last_name ajoutés à la table users
- README complet avec toutes les sections API
- 5 commits sur feature/backend

**Bloqué / pas fait :** Bloc 5 (CI/CD), 6 (Tests), 7 (ELK optionnel), 8 (Déploiement).

**Décision prise :** Next.js non containerisé en dev (reporté Bloc 8). JWT jose (ADR-0004).

**Prochain démarrage :** Bloc 5 — CI/CD self-hosted runner (GitHub Actions + runner local).

---

## 2026-05-11 — Session 2 (Blocs 2, 3, 4a & 4b — Auth JWT + CRUD Users/Company/Farms)

**Objectif visé :** Implémenter l'auth JWT et les endpoints CRUD de base.

**Fait :**
- Blocs 2 & 3 : clients DB singleton, route /api/health, healthcheck MongoDB
- Bloc 4a : auth JWT avec jose — register, login, refresh, middleware verify
- Bloc 4b : CRUD Users, Company, Farms avec protection requireAuth/isAdmin
- ADR-0004 créé (JWT stateless avec jose)
- first_name/last_name ajoutés à la table users (ALTER TABLE + SQL ref)
- README mis à jour avec toutes les sections API

**Bloqué / pas fait :** Bloc 4c (Kits/Parcelles/IoT) et 4d (météo) restants.

**Décision prise :** Next.js non containerisé en dev (reporté Bloc 8). JWT jose retenu (ADR-0004).

**Prochain démarrage :** Bloc 4c — CRUD Parcelles, Kits, IoT (mesures, graphiques, photos MinIO).

---

## 2026-05-11 — Session 2 (Blocs 2 & 3 complets — Intégration Next.js API + Docker healthchecks)

**Objectif visé :** Connecter Next.js aux 3 services DB, valider via health route, et s'assurer que les conteneurs sont healthy.

**Fait :**
- Installation des clients DB : `pg`, `mongoose`, `minio` + `@types/pg`
- Création des modules singleton `lib/db/postgres.ts`, `lib/db/mongo.ts`, `lib/db/minio.ts`
- Route `GET /api/health` créée et testée : `ok` avec Docker up, `degraded` avec Docker off
- Healthcheck MongoDB ajouté dans `docker-compose.dev.yml` (Postgres et MinIO en avaient déjà un)
- Les 3 services sont `healthy` confirmé

**Bloqué / pas fait :** Service Next.js non containerisé dans le Compose (reporté au Bloc 8 prod).

**Décision prise :** Next.js reste lancé via `npm run dev` en dev — pas de conteneur Next.js en développement.

**Prochain démarrage :** Bloc 4 — Coordination mobile/API : définir les endpoints que l'app Expo du coéquipier va consommer.

---

## 2026-05-11 — Session 2 (Bloc 2 complet — Intégration Next.js API)

**Objectif visé :** Connecter Next.js aux 3 services DB et valider via une route health.

**Fait :**
- Installation des clients DB : `pg`, `mongoose`, `minio` + `@types/pg`
- Création des modules singleton `lib/db/postgres.ts`, `lib/db/mongo.ts`, `lib/db/minio.ts` (cache `globalThis` pour le hot-reload dev)
- Route `GET /api/health` créée dans `app/api/health/route.ts`
- Test validé : `status: ok` avec Docker up, `status: degraded` avec Docker off

**Bloqué / pas fait :** Rien de bloquant.

**Décision prise :** Pattern singleton `globalThis` pour les connexions DB (standard Next.js dev HMR).

**Prochain démarrage :** Bloc 3 — Docker Compose + healthchecks : s'assurer que Next.js ne démarre qu'une fois les DB prêtes.

---

## 2026-05-10 — Session 1 (Bloc 1 complet — Socle BDD)

**Objectif visé :** Mettre en place toute la stack BDD locale opérationnelle.

**Fait :**
- Migration Express → Next.js 16 (App Router + Tailwind + TypeScript) dans `backend_next/`
- `docker-compose.dev.yml` : Postgres+TimescaleDB + MongoDB + MinIO liés à `backend_next/.env`
- `.env` généré avec credentials cryptographiques (hex + base64)
- 10 tables PostgreSQL créées + hypertable `mesure` TimescaleDB activée
- Seed complet : 2 companies, 5 farms, 15 parcelles, ~100 capteurs, ~294k mesures, 50 alertes Mongo, 50 prédictions IA, 5 photos MinIO
- `README.md` créé à la racine (installation + services + ports)
- Règle README intégrée dans CLAUDE.md (mise à jour obligatoire à chaque étape env)
- Coéquipier identifié : Gregoire (mobile/)
- ADRs créés : ELK Option B, self-hosted runner, stratégie Git

**Bloqué / pas fait :** Rien de bloquant.

**Décision prise :** MongoDB local Docker (au lieu d'Atlas), Next.js (au lieu d'Express) pour le panneau admin web.

**Prochain démarrage :** Bloc 2 — installer les clients DB dans Next.js (`pg`, `mongoose`, `minio`) et créer la route `/api/health` pour valider les connexions depuis le code Next.js.

---

## 2026-05-10 — Session 0 (Organisation & Architecture)

**Objectif visé :** Poser l'architecture, les décisions techniques et la feuille de route complète.

**Fait :**
- Décision ELK Option B validée (ADR-0001)
- Décision self-hosted runner validée (ADR-0002)
- Décision stratégie Git validée (ADR-0003)
- ROADMAP.md créé avec les 8 blocs
- CLAUDE.md mis à jour pour refléter le vrai projet TechFarm
- Structure doc/adr/ et doc/journal/ initialisée

**Bloqué / pas fait :** Aucun blocage. ELK reste optionnel selon disponibilité.

**Décision prise :** ADR-0001, ADR-0002, ADR-0003

**Prochain démarrage :** Bloc 2 — installer les clients DB dans Next.js (`pg`, `mongoose`, `minio`) et créer la route `/api/health` pour valider les connexions.
