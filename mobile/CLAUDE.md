# CLAUDE.md — TechFarm Front (Expo)

Mémoire persistante. À lire au début de chaque session.

---

## Mode de travail — RÈGLE FONDAMENTALE

1. Présenter le plan numéroté avant tout développement
2. Attendre le GO explicite avant de commencer
3. Implémenter UNE seule étape à la fois
4. Résumer ce qui a été fait à la fin de chaque étape
5. Demander explicitement la validation avant la suivante
6. Ne jamais enchaîner sans confirmation

### Format plan
```
## Plan d'implémentation
Étape 1 : [description courte]
Étape 2 : [description courte]
On commence par l'étape 1 ?
```

### Format fin d'étape
```
## Étape X/N terminée
- Ce qui a été fait : [résumé]
- Fichiers modifiés : [liste]
- Point d'attention : [si besoin]
Prêt pour l'étape suivante ?
```

### Règles supplémentaires
- Si une étape est trop grosse → la découper
- Si un problème détecté → le signaler AVANT de coder
- Toujours expliquer le POURQUOI d'un choix technique
- En cas de doute sur le périmètre → poser la question
- **Contrat API** : toute modification d'un appel API (nouvel endpoint, nouveau paramètre, changement de réponse attendue) doit être signalée à Rudolph avant d'être codée — le contrat est partagé
- **mobile/ROADMAP.md** : mettre à jour l'état des blocs (`[ ]` → `[~]` → `[x]`) à chaque étape terminée — montrer le diff au user pour validation avant écriture

---

## Projet

**TechFarm** — Plateforme de monitoring agricole IoT.

- **Moi (Grégoire)** : Application mobile + desktop terrain (Expo / React Native, dans `mobile/`)
- **Coéquipier (Rudolph)** : Next.js API + BDD + Docker + CI/CD (dans `backend_next/`)
- **Backend externe** : ingestion capteurs IoT, génération alertes, modèles IA (consommés via API Rudolph)

---

## Stack technique

| Composant | Technologie |
|---|---|
| Framework mobile + desktop terrain | Expo / React Native (JavaScript) |
| Navigation | React Navigation v7 (Stack) |
| Carte | Leaflet + react-leaflet (web), MapPicker natif |
| Graphiques | SVG maison (SvgLineChart, SvgDonut) |
| Stockage token | AsyncStorage (`techfarm_access_token`) |
| Internationalisation | i18n maison (`src/i18n/`) — fr / en |
| Client API | `src/services/api.js` — apiFetch + auto-refresh 401 |
| Notifications UI | ToastContext + ToastContainer |

**Hiérarchie consommée :** Company → Farm → Parcelle → Kit → Capteur → Mesure
**URL API :** `EXPO_PUBLIC_API_URL` dans `.env` (défaut : `http://localhost:3000`)

---

## Décisions actives

| ADR | Décision |
|---|---|
| ADR-0003 | GitFlow main/develop/feature — ownership `mobile/` = Grégoire, `backend_next/` = Rudolph |
| ADR-0004 | Auth JWT stateless — access token Bearer + refresh via cookie httpOnly, stocké dans AsyncStorage |
| ADR-0005 | Décisions front Expo — responsive 820px, dashboard draggable, i18n maison, AsyncStorage (→ SecureStore à migrer) |

Détail dans `doc/adr/`.
Ne pas modifier `backend_next/` sans coordination avec Rudolph.

---

## Roadmap (état macro)

```
[x] Bloc 1 — Auth & Navigation
[~] Bloc 2 — Dashboard mobile (widgets draggables)
[~] Bloc 3 — Dashboard desktop (5 panels + pages)
[~] Bloc 4 — Écrans app (Parcelles, Alertes, Account, Company)
[ ] Bloc 5 — Qualité & robustesse (SecureStore, TypeScript, tests)
[ ] Bloc 6 — i18n & UX (traductions complètes, états erreur cohérents)
```

Détail complet dans `mobile/ROADMAP.md`.

---

## Fin de session — procédure obligatoire

À faire à chaque fin de session (équivalent `/save-session`) :

1. Mettre à jour `doc/journal/SESSION-LOG-front.md` — nouvelle entrée en haut, template :
   ```
   ## AAAA-MM-JJ — Session N (Bloc X.Y — titre)
   Objectif visé / Fait / Bloqué / Décision prise / Prochain démarrage
   ```
2. Mettre à jour `mobile/ROADMAP.md` — passer les blocs terminés à `[x]`, en cours à `[~]`
3. Si une décision technique a été prise → créer `doc/adr/00XX-titre.md` et l'ajouter dans ce fichier (section Décisions actives)

---

## Reprendre une session (30 secondes)

1. Lire `doc/journal/SESSION-LOG-front.md` — dernière entrée
2. Champ **"Prochain démarrage"** = première action à faire
3. Coder
