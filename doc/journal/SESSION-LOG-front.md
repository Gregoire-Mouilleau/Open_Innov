# Journal de sessions — TechFarm Front (Expo / React Native)

Ordre antichronologique : la session la plus récente est toujours en haut.
Remplir en 5 min max à la fin de chaque session.
Journal backend : `doc/journal/SESSION-LOG-back.md`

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

## 2026-06-18 — Session 0 (État initial — Capture de l'existant)

**Objectif visé :** Capturer l'état du front Expo au moment de la mise en place du workflow.

**Fait :**
- Bloc 1 — Auth & Navigation complet : LoginScreen, RegisterScreen, stack Auth/App, token AsyncStorage, router responsive (< 820px mobile / ≥ 820px desktop)
- Bloc 2 — Dashboard mobile : widgets draggables (température, humidité, alertes, carte, caméra), hook `useDashboardData` (402 lignes, 8 appels API orchestrés), graphiques SVG (LineChart, Donut)
- Bloc 3 — Dashboard desktop : layout 5 panels (Navbar, LeftPanel, CenterCol, RightPanel, bottom charts), 7 pages desktop (Alertes, Caméras, Capteurs, Fermes, Historique, Parcelles, Rapports), carte Leaflet + marqueurs capteurs
- Bloc 4 — Écrans app : ParcellesScreen, ParcelleDetailScreen, AlertesScreen, AccountSettingsScreen, CompanyScreen
- Service API complet (`src/services/api.js`, 299 lignes) : apiFetch avec auto-refresh 401, timeout 30s, erreurs typées (ErrorType), tokenStorage
- i18n maison (`src/i18n/`) : fr/en, `t()` et `setLanguage()`
- Composants UI : ToastContext + ToastContainer, DevToastTester
- Utils : jwt.js (decode sans vérif), format.js, geo.js, culture.js

**Bloqué / pas fait :**
- Migration AsyncStorage → Expo SecureStore (tokens en clair)
- Migration JavaScript → TypeScript
- Tests composants / hooks
- Complétion traductions fr/en
- Gestion états de chargement / erreur cohérente sur tous les écrans

**Décision prise :** ADR-0005 créé — décisions front Expo (responsive 820px, dashboard draggable, i18n maison, AsyncStorage)

**Prochain démarrage :** Définir le prochain bloc à implémenter avec Rudolph (coordination API si besoin) puis mettre à jour `mobile/ROADMAP.md`.
