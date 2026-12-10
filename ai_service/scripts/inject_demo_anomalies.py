"""Injecte des anomalies de démonstration dans les mesures récentes (pour la soutenance).

- un pic brutal sur un capteur de température ;
- un capteur d'humidité du sol figé pendant 4 h ;
- une valeur physiquement impossible (humidité de l'air à 180 %).

Usage : python -m scripts.inject_demo_anomalies
Puis : POST http://localhost:8000/run/anomalies
"""
from __future__ import annotations

from datetime import timedelta

from app import db


def _capteur(cur, ctype: str, offset: int = 0):
    cur.execute("SELECT id FROM capteur WHERE type = %s AND actif ORDER BY id OFFSET %s LIMIT 1", (ctype, offset))
    row = cur.fetchone()
    return row["id"] if row else None


def main() -> None:
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT MAX(time) AS t FROM mesure")
        last = cur.fetchone()["t"]
        done = []

        cid = _capteur(cur, "temperature")
        if cid:
            t = last - timedelta(hours=3)
            cur.execute("""UPDATE mesure SET valeur = valeur + 22 WHERE capteur_id = %s
                           AND time BETWEEN %s AND %s""", (cid, t, t + timedelta(minutes=30)))
            done.append(f"pic +22 °C sur le capteur température #{cid}")

        cid = _capteur(cur, "humidite_sol", 1)
        if cid:
            t = last - timedelta(hours=4)
            cur.execute("SELECT valeur FROM mesure WHERE capteur_id = %s AND time >= %s ORDER BY time LIMIT 1", (cid, t))
            v = cur.fetchone()
            if v:
                cur.execute("UPDATE mesure SET valeur = %s WHERE capteur_id = %s AND time >= %s",
                            (v["valeur"], cid, t))
                done.append(f"capteur humidité sol #{cid} figé à {v['valeur']}")

        cid = _capteur(cur, "humidite_air")
        if cid:
            cur.execute("""UPDATE mesure SET valeur = 180 WHERE capteur_id = %s AND time = (
                             SELECT MAX(time) FROM mesure WHERE capteur_id = %s)""", (cid, cid))
            done.append(f"valeur impossible (180 %) sur le capteur humidité air #{cid}")

    print("✅ Anomalies injectées :\n - " + "\n - ".join(done))


if __name__ == "__main__":
    main()
