# Commande — Maquette ferme connectée (lot 2)

**Date :** 2026-12-10
**Référence :** [ADR-0006](../adr/0006-iot-raspberry-pi-vs-esp32.md) · fiche de montage [maquette-ferme-connectee.html](maquette-ferme-connectee.html)
**Statut :** à valider avec Antoine ASK (IoT) avant commande

Prix sans « ~ » : liste de matériel du CDC (`doc/OpenInnovation-CDC-M1B1_v3.docx.md`, section 5).
Prix « ~ » : estimations à vérifier chez le fournisseur.

---

## Déjà en stock (0 €)

- [x] Raspberry Pi (MyDiL)
- [x] ESP32-CAM
- [x] DHT22 (température + humidité de l'air)
- [x] Breadboard
- [x] Fils de pont
- [x] Résistances (10 kΩ, 20 kΩ, 220 Ω, 330 Ω)
- [x] LED (verte, bleue, rouge)

---

## À commander — commun aux deux scénarios

| # | Composant | Rôle | Prix | Lien / remarque |
|---|---|---|---:|---|
| 1 | Capteur pH Gravity | pH (MCP3008 CH1) | 33,50 € | [store.arduino.cc](https://store.arduino.cc/products/gravity-analog-ph-sensor-meter-kit) — vérifier V1 (5 V) ou V2 (3,3 V) |
| 2 | Débitmètre DFRobot | Débit d'eau (GPIO17) | 9,00 € | [dfrobot.com](https://www.dfrobot.com/product-1517.html) — vérifier débit minimum et diamètre |
| 3 | Carte microSD 32 Go | Système du Pi | ~6,00 € | Seulement si le Pi n'en a pas |
| 4 | BH1750 | Luminosité (I2C) | 5,90 € | [gotronic.fr](https://www.gotronic.fr/art-capteur-de-lumiere-bh1750-ada4681-33469.htm) |
| 5 | Capteur d'humidité du sol capacitif | Humidité du sol (MCP3008 CH0) | 5,32 € | [rs-online.com](https://fr.rs-online.com/web/p/kits-de-developpement-pour-capteur/2049892) |
| 6 | Jardinière + terreau + plants | Support de la maquette | ~5,00 € | Jardinerie / grande surface |
| 7 | MCP3008 | Convertisseur analogique → numérique | 4,50 € | Indispensable avec le Pi |
| 8 | MQ-135 | Qualité de l'air (MCP3008 CH2) | 4,00 € | [electronicaembajadores.com](https://www.electronicaembajadores.com/fr/Productos/Detalle/SSGAMQ135/capteurs/capteur-de-gaz/mq-135-capteur-de-gaz-de-qualite-de-linchesair/) |
| 9 | Mini-pompe immergée 3–5 V | Arrosage | 3,00 € | [kubii.com](https://www.kubii.com/en/component-kits/3715-micro-submersible-water-pump-dc-3v-5v-3272496312029.html) |
| 10 | Tuyau silicone + réservoir | Circuit d'eau | ~2,00 € | Bocal de récupération possible |
| 11 | MOSFET IRLZ44N | Commande de la pompe | 1,00 € | Modèle **logic-level** obligatoire |
| 12 | Diode 1N4007 | Protection du MOSFET | ~0,50 € | |
| | **Sous-total commun** | | **≈ 79,72 €** | ≈ 73,72 € si microSD déjà là |

---

## Caméra — choisir un scénario

| | A · ESP32-CAM (en stock) | B · OV5647 sur le Pi |
|---|---|---|
| Pièce à commander | ESP32-CAM-MB (programmation USB), ~4 €, seulement sans adaptateur USB-TTL | Caméra OV5647 + nappe, ~9 € (Pi 5 : nappe 22→15 broches) |
| Programmation | Second programme C++ (Arduino IDE) | Même script Python que les capteurs (picamera2) |
| Alimentation | Chargeur USB 5 V séparé (≥ 500 mA) | Fournie par le Pi |
| Liaison | Wi-Fi, placement libre | Nappe, < 1 m du Pi environ |

- [ ] **Scénario retenu :** A ☐ / B ☐

---

## Totaux

| Scénario | Total | Sans achats conditionnels (microSD, ESP32-CAM-MB) |
|---|---:|---:|
| A · ESP32-CAM | **≈ 83,72 €** | ≈ 73,72 € |
| B · OV5647 | **≈ 88,72 €** | ≈ 82,72 € |

---

## Avant de passer commande

- [ ] Vérifier la version du capteur pH (V1 5 V → pont diviseur ; V2 3,3 V → direct)
- [ ] Vérifier le débit minimum du débitmètre face au débit de la pompe (~1–2 L/min)
- [ ] Vérifier que le diamètre du tuyau correspond à la pompe et au débitmètre
- [ ] Vérifier si le Pi MyDiL est fourni avec carte microSD et alimentation 5 V / 3 A
- [ ] Choisir le scénario caméra
- [ ] Validation Antoine (IoT)
