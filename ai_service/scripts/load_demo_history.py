"""Remplace les mesures des capteurs cœur par un historique simulé RÉALISTE.

Le seed génère du bruit aléatoire : les prévisions d'irrigation n'y ont pas de
sens. Ce script réécrit les N derniers jours de mesures (humidité du sol,
température, humidité de l'air) de chaque parcelle avec le simulateur physique,
pour une démo cohérente (sol qui sèche, pluie, irrigations…).

⚠️ Supprime les mesures existantes de ces capteurs sur la période.

Usage : python -m scripts.load_demo_history --days 14
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta

import numpy as np

from app import db
from app.config import CAPTEUR_BOUNDS
from app.simulation import simulate_parcelle

COLONNES = {"humidite_sol": "sol", "temperature": "temp", "humidite_air": "hum_air"}


def main(days: int, seed: int) -> None:
    rng = np.random.default_rng(seed)
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    start = now - timedelta(days=days)
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("""SELECT k.parcelle_id, ca.id, ca.type FROM capteur ca JOIN kit k ON k.id = ca.kit_id
                       WHERE ca.type IN ('humidite_sol','temperature','humidite_air') ORDER BY 1, 2""")
        capteurs = cur.fetchall()
        parcelles = sorted({c["parcelle_id"] for c in capteurs})
        total = 0
        for pid in parcelles:
            sim = simulate_parcelle(rng, days=days + 1)
            sim = sim.iloc[-days * 24 - 1:].reset_index(drop=True)
            for c in [c for c in capteurs if c["parcelle_id"] == pid]:
                serie = sim[COLONNES[c["type"]]].to_numpy()
                lo, hi = CAPTEUR_BOUNDS[c["type"]]
                cur.execute("DELETE FROM mesure WHERE capteur_id = %s AND time >= %s", (c["id"], start))
                rows = []
                for i in range(len(serie) - 1):
                    for q in range(4):  # 1 point / 15 min, interpolé entre deux heures
                        v = serie[i] + (serie[i + 1] - serie[i]) * q / 4 + rng.normal(0, 0.15)
                        v = min(max(float(v), lo), hi)
                        rows.append((start + timedelta(minutes=60 * i + 15 * q), c["id"], round(v, 2)))
                with cur.copy("COPY mesure (time, capteur_id, valeur) FROM STDIN") as cp:
                    for r in rows:
                        cp.write_row(r)
                total += len(rows)
        print(f"✅ {total} mesures simulées écrites pour {len(parcelles)} parcelle(s) sur {days} jours")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=14)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    main(a.days, a.seed)
