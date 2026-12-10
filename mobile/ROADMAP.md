# ROADMAP — TechFarm Front (Expo)

Feuille de route du frontend mobile + desktop terrain.
Mise à jour à chaque bloc terminé.
Détail des sessions dans `doc/journal/SESSION-LOG-front.md`.
Décisions techniques dans `doc/adr/`.
Roadmap backend dans `ROADMAP.md` (racine).

---

## Légende
- [ ] À faire
- [~] En cours
- [x] Terminé

---

## Bloc 1 — Auth & Navigation ✅
**Objectif :** Authentification fonctionnelle, navigation entre les stacks.

- [x] 1.1 — LoginScreen + RegisterScreen (formulaires, appels `/api/auth/login` et `/api/auth/register`)
- [x] 1.2 — Stack Auth / App, tokenStorage AsyncStorage, détection session au démarrage
- [x] 1.3 — Router responsive : `useWindowDimensions` → mobile < 820px / desktop ≥ 820px

**Livrables :** Login fonctionnel, token stocké, navigation correcte selon l'état de session.

---

## Bloc 2 — Dashboard mobile [~]
**Objectif :** Tableau de bord mobile avec widgets temps réel.

- [x] 2.1 — Widgets draggables : température, humidité air, humidité sol, alertes, carte, caméra, parcelles
- [x] 2.2 — Hook `useDashboardData` : orchestration 8+ appels API (farms, parcelles, kits, mesures, alertes, capteurs, cultures, caméras)
- [x] 2.3 — Graphiques SVG maison : `SvgLineChart` (courbes 24h), `SvgDonut` (score santé cultures)
- [x] 2.4 — Sélecteur de ferme multi-fermes, score santé adapté par culture
- [ ] 2.5 — Ajout widget météo (proxy `/api/meteo` déjà disponible côté backend)
- [ ] 2.6 — Rafraîchissement automatique (polling ou pull-to-refresh)

**Livrables :** Dashboard mobile avec données réelles, graphiques 24h, score santé cultures.

---

## Bloc 3 — Dashboard desktop [~]
**Objectif :** Interface large écran pour usage terrain sur tablette / laptop.

- [x] 3.1 — Layout 5 panels : Navbar, LeftPanel (KPI), CenterCol (carte + alertes), RightPanel (capteurs), bottom charts
- [x] 3.2 — Pages desktop : AlertesPage, CamerasPage, CapteursPage, FermesPage, HistoriquePage, ParcellesPage, RapportsPage
- [x] 3.3 — Carte Leaflet + marqueurs capteurs géolocalisés, `MapPicker` pour placement
- [ ] 3.4 — RapportsPage : export données (CSV ou PDF)
- [ ] 3.5 — HistoriquePage : filtres par date / capteur / parcelle

**Livrables :** Interface desktop complète, navigable, carte opérationnelle.

---

## Bloc 4 — Écrans app [~]
**Objectif :** Écrans métier consommables par les agriculteurs terrain.

- [x] 4.1 — ParcellesScreen (liste) + ParcelleDetailScreen (détail + photos MinIO)
- [x] 4.2 — AlertesScreen : liste filtrée, modal détail, marquage lu/non-lu
- [x] 4.3 — AccountSettingsScreen : profil user, changement mot de passe
- [x] 4.4 — CompanyScreen : infos company, gestion membres
- [ ] 4.5 — Écran Capteurs : liste par parcelle, statut actif/inactif
- [ ] 4.6 — Écran Caméras : flux live + miniature (CamEmbed + CamPulse)

**Livrables :** Parcours agriculteur complet : parcelles → kits → mesures → alertes.

---

## Bloc 5 — Qualité & robustesse [ ]
**Objectif :** Code sécurisé, typé, testé.

- [ ] 5.1 — Migration `AsyncStorage` → `expo-secure-store` pour les tokens (chiffrement au repos)
- [ ] 5.2 — Migration JavaScript → TypeScript (`src/**/*.js` → `.ts` / `.tsx`)
- [ ] 5.3 — Tests composants clés : `useAuth`, `useDashboardData`, `LoginScreen` (Jest + RNTL)
- [ ] 5.4 — Validation formulaires : Login (email format, longueur password), Register (champs requis)

**Livrables :** Tokens chiffrés, couverture tests > 50% sur les hooks critiques.

---

## Bloc 6 — i18n & UX [ ]
**Objectif :** Expérience utilisateur soignée, internationalisation complète.

- [ ] 6.1 — Audit et complétion des clés de traduction fr/en manquantes
- [ ] 6.2 — États de chargement cohérents sur tous les écrans (skeleton ou spinner unifié)
- [ ] 6.3 — États d'erreur cohérents : message utilisateur lisible sur chaque écran (pas seulement Toast global)
- [ ] 6.4 — Accessibilité de base : labels, contrastes, taille texte minimale

**Livrables :** App entièrement traduite fr/en, états vides et erreurs gérés sur tous les écrans.

---

## Hors périmètre (backend Rudolph / équipe externe)
Ces éléments sont gérés par Rudolph ou l'équipe externe — le front les consomme via l'API :
- Schéma BDD, migrations, seed
- Auth JWT (génération tokens, refresh)
- Ingestion capteurs IoT temps réel
- Génération alertes automatiques
- Modèles IA (`predictions_ia`)
- Docker Compose, CI/CD, déploiement
