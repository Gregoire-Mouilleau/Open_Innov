"""Démo de l'IA TechFarm SANS base de données ni Docker.

Crée de fausses parcelles et de faux capteurs en mémoire, puis :
  1. entraîne le modèle d'irrigation et affiche ses scores ;
  2. donne un conseil d'arrosage pour 4 parcelles, et compare la prédiction
     à ce qui s'est « réellement » passé 24 h plus tard ;
  3. simule 3 pannes de capteurs et montre que l'IA les détecte.

Usage (depuis le dossier ai_service) :  python demo_sans_bdd.py
"""
import sys

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")  # emojis lisibles dans le terminal Windows

from app.anomalies import detect
from app.features import build_live_features, to_matrix
from app.irrigation import load_model, recommend
from app.simulation import simulate_parcelle

LIGNE = "─" * 70

# ─── 1. Le modèle ─────────────────────────────────────────────────────────────
print(LIGNE)
print("1) MODÈLE D'IRRIGATION (Gradient Boosting, scikit-learn)")
print(LIGNE)
print("Chargement / entraînement du modèle (≈ 15 s la première fois)...")
bundle = load_model()
m = bundle["metrics"]
print(f"  • Entraîné sur {m['nb_exemples']} exemples simulés")
print(f"  • Erreur moyenne à 24 h : {m['mae_points_humidite']} point d'humidité")
print(f"  • Méthode naïve « demain = aujourd'hui » : {m['mae_baseline_persistance']} point")
print(f"  • ➜ Notre IA est {m['gain_vs_baseline_pct']} % plus précise\n")

# ─── 2. Conseils d'arrosage ───────────────────────────────────────────────────
print(LIGNE)
print("2) CONSEILS D'ARROSAGE POUR 4 PARCELLES (fausses données)")
print(LIGNE)

PARCELLES = [  # nom, culture, plage idéale d'humidité du sol (%), surface (ha)
    ("Parcelle Nord", "Maïs", 50, 70, 5),
    ("Parcelle Est", "Blé", 40, 60, 3),
    ("Coteau", "Vigne", 30, 55, 2),
    ("Serre", "Tomate", 60, 80, 1),
]
rng = np.random.default_rng(2026)

for nom, culture, smin, smax, ha in PARCELLES:
    sim = simulate_parcelle(rng, days=40)
    # on choisit un moment SANS arrosage dans les 24 h suivantes,
    # pour pouvoir comparer la prédiction à la réalité
    irr = sim["irrig"].to_numpy()
    candidats = [t for t in range(48, len(sim) - 25) if irr[t + 1:t + 25].sum() == 0]
    t = candidats[-1]

    # ce que verraient les capteurs : les 24 dernières heures
    passe = sim.iloc[t - 23:t + 1]
    hourly = pd.DataFrame({
        "humidite_sol": passe["sol"].to_numpy(),
        "temperature": passe["temp"].to_numpy(),
        "humidite_air": passe["hum_air"].to_numpy(),
    }, index=pd.date_range("2026-06-01", periods=24, freq="h"))
    # ce que dirait la météo (open-meteo) pour les 24 h à venir
    futur = sim.iloc[t + 1:t + 25]
    meteo = {"pluie_24h": float(futur["pluie"].sum()),
             "et0_24h": float(futur["et0"].sum()),
             "temp_max_24h": float(futur["temp"].max())}

    feats = build_live_features(hourly, meteo)
    prevu = feats["sol_now"] + float(bundle["model"].predict(to_matrix([feats]))[0])
    reel = float(sim["sol"].iloc[t + 24])
    reco = recommend(feats["sol_now"], prevu, 0, smin, smax, ha, meteo["pluie_24h"])

    print(f"\n🌱 {nom} — {culture} (idéal {smin}–{smax} %, {ha} ha)")
    print(f"   Capteurs : sol {feats['sol_now']:.1f} %, temp. moy. {feats['temp_mean_24h']:.1f} °C, "
          f"pluie prévue {meteo['pluie_24h']:.1f} mm")
    print(f"   🤖 IA : humidité prévue dans 24 h = {prevu:.1f} %   (réel : {reel:.1f} %, "
          f"écart {abs(prevu - reel):.1f})")
    print(f"   💡 Conseil [{reco['action']}] : {reco['recommandation']}")

# ─── 3. Détection d'anomalies ─────────────────────────────────────────────────
print("\n" + LIGNE)
print("3) DÉTECTION D'ANOMALIES (règles + Isolation Forest)")
print(LIGNE)


def capteur(cid, ctype, base, amp, bruit, seed):
    """14 jours de mesures toutes les 15 min, avec un cycle jour/nuit."""
    r = np.random.default_rng(seed)
    t = pd.date_range("2026-06-01", periods=14 * 96, freq="15min")
    h = t.hour + t.minute / 60
    v = base + amp * np.sin((h - 9) * np.pi / 12) + r.normal(0, bruit, len(t))
    return pd.DataFrame({"time": t, "capteur_id": cid, "valeur": v, "type": ctype, "parcelle_id": 1})


temp = capteur(1, "temperature", 20, 6, 0.3, 1)
sol = capteur(2, "humidite_sol", 55, 1, 0.3, 2)
air = capteur(3, "humidite_air", 65, 10, 1.0, 3)
normal = capteur(4, "temperature", 18, 5, 0.3, 4)

print("Pannes simulées dans les dernières 24 h :")
temp.loc[temp.index[-12:-10], "valeur"] += 22
print("  • capteur #1 (température) : pic soudain de +22 °C")
sol.loc[sol.index[-14:], "valeur"] = 54.2
print("  • capteur #2 (humidité sol) : bloqué sur la même valeur pendant 3 h 30")
air.loc[air.index[-1], "valeur"] = 180
print("  • capteur #3 (humidité air) : valeur impossible de 180 %")
print("  • capteur #4 (température) : fonctionne normalement\n")

df = pd.concat([temp, sol, air, normal], ignore_index=True)
alertes = detect(df, df["time"].max() - pd.Timedelta(hours=24))
print(f"🤖 L'IA a trouvé {len(alertes)} anomalie(s) :")
for a in alertes:
    icone = "🔴" if a["severite"] == "critical" else "🟠"
    print(f"  {icone} {a['message']}")
if not any(a["capteur_id"] == 4 for a in alertes):
    print("  ✅ Aucune fausse alerte sur le capteur #4 qui fonctionne normalement")
print(LIGNE)
