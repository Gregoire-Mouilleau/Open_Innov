# ADR-0004 — Authentification JWT avec `jose`

**Date :** 2026-05-11
**Statut :** Accepté

## Contexte

Le projet TechFarm expose des API Routes Next.js consommées par deux clients :
- L'application mobile Expo (coéquipier Gregoire) via Bearer token HTTP
- Le panneau admin web Next.js via cookie

Il faut un mécanisme d'auth stateless compatible avec les deux surfaces.

## Décision

Authentification par **JWT stateless** avec la librairie **`jose`** :

- **Access token** — durée de vie courte (15 min), envoyé en header `Authorization: Bearer <token>`
- **Refresh token** — durée de vie longue (7 jours), stocké en cookie `httpOnly` pour le web, `SecureStore` pour Expo
- **`jose`** est retenu car compatible Next.js App Router (edge-safe), contrairement à `jsonwebtoken` qui requiert le runtime Node.js

## Alternatives écartées

| Option | Raison du rejet |
|---|---|
| NextAuth.js | Pensé pour le web, complexe à intégrer avec Expo mobile |
| `jsonwebtoken` | Non compatible runtime Edge Next.js |

## Conséquences

- Toutes les routes protégées vérifient le Bearer token via un middleware `lib/auth/verify.ts`
- Le refresh token est géré par un endpoint dédié `POST /api/auth/refresh`
- Côté Expo : tokens stockés dans `SecureStore` (jamais en `AsyncStorage` plain)
