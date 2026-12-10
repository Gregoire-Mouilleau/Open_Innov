# ADR-0006 — Carte IoT des kits : Raspberry Pi (prototype) puis ESP32 + passerelle Pi (cible)

**Date :** 2026-12-10
**Statut :** Proposé — à valider avec Antoine ASK (IoT)
**Auteur :** Rudolph Attisso

## Contexte

Le lot 2 (Terrain et intelligence) équipe chaque parcelle d'un kit : capteurs (température, humidité de l'air et du sol, luminosité, débit d'eau), commande de pompe d'arrosage, et caméra pour la détection des maladies par IA.

Deux documents divergent sur la carte à utiliser :
- **CDC client** et liste de matériel (`doc/OpenInnovation-CDC-M1B1_v3.docx.md`, section 5) : **Raspberry Pi**, déjà disponible chez MyDiL.
- **Business plan** (`doc_privée/business_plan.md`) : kits **ESP32/Arduino + LoRaWAN** pour la phase de validation terrain.

Il faut trancher pour le prototype, sans fermer la porte au déploiement réel.

---

## Comparatif

| Critère | ESP32 | Raspberry Pi |
|---|---|---|
| Nature | Microcontrôleur (un programme) | Ordinateur Linux |
| Prix | ~5–10 € | ~52 € (0 € : déjà dispo MyDiL) |
| Consommation | Très faible (µA en veille) — pile / solaire | ~3–5 W en continu — secteur ou grosse batterie |
| Entrées analogiques | Intégrées (MCP3008 inutile) | Absentes → MCP3008 obligatoire |
| Caméra + IA | ESP32-CAM basique, pas d'IA embarquée | Caméra + IA légère locale ou envoi d'images |
| Langage | C++ / MicroPython | Python (même écosystème que l'IA) |
| Robustesse | Redémarrage instantané, tolère les coupures | Risque de corruption de la carte SD sur coupure |

---

## Décision

### Prototype (lot 2, démonstration) → Raspberry Pi seul
Un Raspberry Pi par kit lit les capteurs (DHT22, BH1750, humidité du sol via MCP3008, débitmètre), pilote la pompe via un MOSFET, gère la caméra et envoie les mesures en HTTP à l'API Next.js.

**Pourquoi :** seule option qui gère caméra + IA ; coût nul (matériel disponible) ; Python commun avec l'équipe IA ; l'alimentation secteur n'est pas une contrainte en démonstration.

### Cible (déploiement terrain) → architecture hybride

```
[ESP32 + capteurs + pompe] ─┐
[ESP32 + capteurs + pompe] ─┼─ LoRa / Wi-Fi ─→ [Raspberry Pi passerelle + caméra/IA] ─→ API TechFarm
[ESP32 + capteurs + pompe] ─┘
```

- **ESP32 par point de mesure** : bas coût, autonome (batterie/solaire), lit l'analogique nativement.
- **Un Raspberry Pi par ferme** : passerelle, caméra et IA, mise en tampon locale des mesures en cas de coupure réseau.

**Pourquoi :** un Pi par parcelle consomme trop et coûte trop cher à l'échelle ; l'ESP32 + LoRa répond à la portée et à l'autonomie exigées sur 45–80 ha.

---

## Alternatives écartées

| Option | Raison du rejet |
|---|---|
| ESP32 seul dès le prototype | Pas de caméra + IA exploitable ; firmware C++ plus long à développer |
| Raspberry Pi par parcelle en production | Consommation et coût incompatibles avec un déploiement sur plusieurs parcelles |
| Automate industriel (PLC) | Hors budget, sur-dimensionné pour le besoin |

---

## Conséquences

- **API inchangée** : le contrat d'ingestion (HTTP vers l'API Next.js → TimescaleDB) reste le même ; seule la source de l'envoi change (kit Pi aujourd'hui, passerelle Pi demain). Format des mesures à figer avec Antoine.
- **Modèle de données inchangé** : la hiérarchie Kit → Capteur → Mesure couvre les deux architectures (un kit = un nœud ESP32 en cible).
- **Coût kit** : ~33 € de capteurs pour le lot 2 hors carte ; le « ~70 € par kit » du CDC client inclut pH et MQ-135 — à aligner.
- **Point ouvert** : choix radio (Wi-Fi vs LoRa) à confirmer après la visite de site (couverture réseau).
