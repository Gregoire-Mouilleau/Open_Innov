# ADR-0005 — Décisions techniques front Expo (TechFarm Mobile)

**Date :** 2026-06-18
**Statut :** Accepté
**Auteur :** Grégoire Mouilleau

## Contexte

L'application front TechFarm cible deux surfaces simultanément depuis un seul codebase Expo :
- **Mobile** : smartphone agriculteur terrain (iOS / Android)
- **Desktop terrain** : tablette ou laptop utilisé en salle ou en champ

Plusieurs décisions d'architecture front ont été prises lors du développement initial et sont ici formalisées.

---

## Décision 1 — Breakpoint responsive 820px

### Décision
Le composant `DashboardRouter` utilise `useWindowDimensions()` pour switcher entre deux expériences :
- **< 820px** → `DashboardScreen` (widgets draggables, UX tactile)
- **≥ 820px** → `DashboardDesktopScreen` (layout 5 panels, clavier/souris)

### Pourquoi 820px
Correspond à la largeur des tablettes iPad standard en mode portrait (768px) avec marge de sécurité. En dessous, l'UX tactile est prioritaire ; au-dessus, un layout dense multi-colonnes est exploitable.

### Alternatives écartées
| Option | Raison du rejet |
|---|---|
| Deux apps séparées | Doublon de maintenance, seed de code dupliqué |
| CSS media queries uniquement | Expo web les supporte mais React Native natif non — `useWindowDimensions` est universel |

---

## Décision 2 — Dashboard mobile avec widgets draggables

### Décision
Le dashboard mobile (`DashboardScreen`) utilise un système de widgets repositionnables par drag-and-drop. Chaque widget est une unité indépendante (température, humidité, alertes, carte, caméra, parcelles).

### Pourquoi
L'agriculteur terrain a des priorités différentes selon la saison et la culture. Un dashboard configurable augmente l'adoption. La configuration par défaut est définie dans `src/constants/dashboard.js`.

### Conséquences
- Chaque widget reçoit les données via `useDashboardData` (hook centralisé)
- L'ajout d'un nouveau widget ne nécessite que l'ajout dans `src/constants/dashboard.js` + un `case` dans `WidgetContent.js`

---

## Décision 3 — i18n maison (sans librairie tierce)

### Décision
L'internationalisation est gérée par un module maison `src/i18n/index.js` exposant `t(key)` et `setLanguage(lang)`. Les traductions sont des fichiers JSON (`fr.json`, `en.json`).

### Pourquoi
- Evite une dépendance lourde (i18next, react-intl) pour un besoin limité à fr/en
- `expo-localization` est utilisé uniquement pour détecter la locale système au démarrage
- Simplicité : un objet JSON, une fonction `t()`, pas de context provider supplémentaire

### Alternatives écartées
| Option | Raison du rejet |
|---|---|
| `react-i18next` | Sur-dimensionné pour 2 langues, configuration complexe avec Expo |
| Strings en dur | Non maintenable, impossible de switcher de langue sans recompiler |

---

## Décision 4 — AsyncStorage pour les tokens (état transitoire)

### Décision actuelle
Les access tokens JWT sont stockés dans `AsyncStorage` (`techfarm_access_token`).

### Pourquoi c'est transitoire
ADR-0004 prescrit `expo-secure-store` (stockage chiffré). L'implémentation actuelle avec `AsyncStorage` est fonctionnelle mais non conforme à ADR-0004 — les tokens sont lisibles en clair sur un appareil rooté.

### Plan de migration
La migration vers `expo-secure-store` est planifiée au **Bloc 5.1** de `mobile/ROADMAP.md`. Elle consiste à remplacer les 3 méthodes de `tokenStorage` dans `src/services/api.js` sans changer le reste du code.

```javascript
// Cible Bloc 5.1 — src/services/api.js
import * as SecureStore from 'expo-secure-store'
export const tokenStorage = {
  get:   ()      => SecureStore.getItemAsync(TOKEN_KEY),
  set:   (token) => SecureStore.setItemAsync(TOKEN_KEY, token),
  clear: ()      => SecureStore.deleteItemAsync(TOKEN_KEY),
}
```

---

## Conséquences globales

- `mobile/CLAUDE.md` référence ces décisions pour guider les sessions futures
- Toute modification du breakpoint 820px ou du système de widgets doit être discutée (impact UX majeur)
- La migration SecureStore (Bloc 5.1) est la priorité qualité n°1 avant déploiement prod
