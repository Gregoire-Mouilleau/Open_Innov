"""Modèle 2 — Détection d'anomalies sur les capteurs et équipements.

Deux niveaux complémentaires :
- **Règles** (sûres, explicables) : valeur hors bornes physiques, capteur figé
  (valeur qui ne bouge plus), capteur muet (plus de données).
- **IsolationForest** (scikit-learn, non supervisé) : apprend pour chaque type de
  capteur à quoi ressemble un comportement normal (niveau, variations, heure de
  la journée) et repère les comportements inhabituels : pics, chutes brutales,
  dérives… Utile aussi côté cybersécurité OT (valeurs injectées / falsifiées).

Les anomalies sont écrites dans la table `alerte` (type = 'anomalie') et les
mesures concernées sont marquées `qualite = 0` (suspect).
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from . import db
from .config import ANOMALY_FLAG_MESURES, ANOMALY_HISTORY_DAYS, ANOMALY_WINDOW_H, CAPTEUR_BOUNDS

log = logging.getLogger(__name__)
MODEL_NAME = "anomaly_detector_v1"

FIGE_MIN_POINTS = 12      # 12 points à 15 min = 3 h sans variation
MUET_APRES_H = 2          # plus de mesure depuis 2 h
SCORE_MIN_Z = 4.0         # l'IsolationForest doit être confirmé par un écart robuste fort


def _load_measures() -> pd.DataFrame:
    return db.query_df(
        f"""
        SELECT m.time, m.capteur_id, m.valeur::float AS valeur, ca.type, k.parcelle_id
        FROM mesure m
        JOIN capteur ca ON ca.id = m.capteur_id
        JOIN kit k ON k.id = ca.kit_id
        WHERE ca.actif
          AND m.time >= (SELECT MAX(time) FROM mesure) - INTERVAL '{ANOMALY_HISTORY_DAYS} days'
        ORDER BY m.capteur_id, m.time
        """
    )


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Features par mesure, calculées capteur par capteur."""
    df = df.sort_values(["capteur_id", "time"]).copy()
    g = df.groupby("capteur_id")["valeur"]
    df["delta"] = g.diff().fillna(0)
    # niveau de référence robuste : médiane / MAD glissantes sur ~24 h (96 points)
    med = g.transform(lambda s: s.rolling(96, min_periods=8).median())
    mad = g.transform(lambda s: (s - s.rolling(96, min_periods=8).median()).abs().rolling(96, min_periods=8).median())
    # MAD minimale : 1 % de la plage physique du type de capteur (évite les divisions par ~0)
    plage = df["type"].map(lambda t: CAPTEUR_BOUNDS.get(t, (0, 100))[1] - CAPTEUR_BOUNDS.get(t, (0, 100))[0])
    mad = np.maximum(mad.fillna(plage * 0.01), plage * 0.01)
    df["z_niveau"] = ((df["valeur"] - med.fillna(df["valeur"])) / (1.4826 * mad)).astype(float)
    dmad = df.groupby("capteur_id")["delta"].transform(
        lambda s: s.abs().rolling(96, min_periods=8).median())
    dmad = np.maximum(dmad.fillna(plage * 0.005), plage * 0.005)
    df["z_delta"] = (df["delta"] / (1.4826 * dmad)).astype(float)
    df["std_1h"] = g.transform(lambda s: s.rolling(4, min_periods=2).std()).fillna(0)
    hour = pd.to_datetime(df["time"]).dt.hour + pd.to_datetime(df["time"]).dt.minute / 60
    df["h_sin"] = np.sin(hour / 24 * 2 * np.pi)
    df["h_cos"] = np.cos(hour / 24 * 2 * np.pi)
    return df


ML_FEATURES = ["z_niveau", "z_delta", "std_1h", "h_sin", "h_cos"]


def detect(df: pd.DataFrame, window_start: pd.Timestamp) -> list[dict]:
    """Retourne la liste des anomalies trouvées dans la fenêtre récente."""
    anomalies: list[dict] = []
    if df.empty:
        return anomalies
    df = add_features(df)
    recent_mask = pd.to_datetime(df["time"]) >= window_start
    df["ml_anomalie"] = False

    # IsolationForest : un modèle par type de capteur, appris sur l'historique
    for ctype, part in df.groupby("type"):
        if len(part) < 200:
            continue
        X = part[ML_FEATURES].to_numpy()
        iso = IsolationForest(n_estimators=150, contamination=0.005, random_state=0).fit(X)
        flagged = iso.predict(X) == -1
        # seuil adaptatif : certains capteurs varient naturellement beaucoup (ex. humidité
        # de l'air lors d'une averse) -> on exige un écart nettement au-delà de leurs extrêmes habituels
        thr_n = max(SCORE_MIN_Z, 1.5 * part["z_niveau"].abs().quantile(0.999))
        thr_d = max(SCORE_MIN_Z * 1.5, 1.5 * part["z_delta"].abs().quantile(0.999))
        strong = (part["z_niveau"].abs() >= thr_n) | (part["z_delta"].abs() >= thr_d)
        df.loc[part.index, "ml_anomalie"] = flagged & strong.to_numpy()

    now = pd.to_datetime(df["time"]).max()
    for cid, part in df[recent_mask].groupby("capteur_id"):
        ctype = part["type"].iloc[0]
        pid = int(part["parcelle_id"].iloc[0])
        lo, hi = CAPTEUR_BOUNDS.get(ctype, (-np.inf, np.inf))

        hors = part[(part["valeur"] < lo) | (part["valeur"] > hi)]
        if not hors.empty:
            v = float(hors["valeur"].iloc[-1])
            anomalies.append(_alerte(pid, cid, "critical", v, hors["time"],
                f"Capteur {ctype} #{cid} : valeur impossible ({v:g}, plage physique {lo:g}–{hi:g}). "
                "Capteur défectueux ou donnée falsifiée."))

        vals = part["valeur"].to_numpy()
        if len(vals) >= FIGE_MIN_POINTS:
            tail = vals[-FIGE_MIN_POINTS:]
            if np.ptp(tail) == 0:
                anomalies.append(_alerte(pid, cid, "warning", float(tail[-1]), part["time"].iloc[-FIGE_MIN_POINTS:],
                    f"Capteur {ctype} #{cid} figé : valeur constante ({tail[-1]:g}) depuis "
                    f"{FIGE_MIN_POINTS * 15 // 60} h. Vérifiez le branchement ou la batterie."))

        ml = part[part["ml_anomalie"] & ~part.index.isin(hors.index)]
        if not ml.empty:
            worst = ml.loc[ml["z_niveau"].abs().idxmax()]
            sens = "pic" if worst["z_niveau"] > 0 else "chute"
            sev = "critical" if abs(worst["z_niveau"]) > 10 else "warning"
            anomalies.append(_alerte(pid, cid, sev, float(worst["valeur"]), ml["time"],
                f"Comportement anormal du capteur {ctype} #{cid} : {sens} inhabituel "
                f"({worst['valeur']:g}, {len(ml)} mesure(s) suspecte(s)). Détecté par IA (IsolationForest)."))

    # Capteurs muets : dernière mesure trop ancienne
    last = df.groupby("capteur_id").agg(time=("time", "max"), type=("type", "first"),
                                        parcelle_id=("parcelle_id", "first"))
    for cid, row in last.iterrows():
        age_h = (now - pd.Timestamp(row["time"])).total_seconds() / 3600
        if age_h >= MUET_APRES_H:
            anomalies.append(_alerte(int(row["parcelle_id"]), cid, "warning", None, pd.Series([], dtype="datetime64[ns]"),
                f"Capteur {row['type']} #{cid} muet : aucune donnée depuis {age_h:.0f} h "
                "(panne, batterie ou coupure réseau)."))
    return anomalies


def _alerte(parcelle_id: int, capteur_id: int, severite: str, valeur: float | None,
            times: pd.Series, message: str) -> dict:
    return {
        "parcelle_id": parcelle_id,
        "capteur_id": int(capteur_id),
        "severite": severite,
        "valeur": valeur,
        "times": list(pd.to_datetime(times)),
        "message": message,
    }


def run(save: bool = True) -> list[dict]:
    df = _load_measures()
    if df.empty:
        return []
    window_start = pd.to_datetime(df["time"]).max() - pd.Timedelta(hours=ANOMALY_WINDOW_H)
    found = detect(df, window_start)

    saved = []
    if save and found:
        with db.connect() as conn, conn.cursor() as cur:
            for a in found:
                # anti-doublon : même capteur + même message déjà signalé dans les 12 dernières heures
                kind = a["message"].split(":")[0]
                cur.execute(
                    """SELECT 1 FROM alerte WHERE capteur_id = %s AND type = 'anomalie'
                       AND message LIKE %s AND created_at >= now() - INTERVAL '12 hours' LIMIT 1""",
                    (a["capteur_id"], kind + "%"),
                )
                if cur.fetchone():
                    continue
                cur.execute(
                    """INSERT INTO alerte (parcelle_id, capteur_id, type, severite, valeur_declenchante, message)
                       VALUES (%s, %s, 'anomalie', %s, %s, %s)""",
                    (a["parcelle_id"], a["capteur_id"], a["severite"], a["valeur"], a["message"]),
                )
                if ANOMALY_FLAG_MESURES and a["times"]:
                    cur.execute(
                        "UPDATE mesure SET qualite = 0 WHERE capteur_id = %s AND time = ANY(%s) AND qualite = 1",
                        (a["capteur_id"], [t.to_pydatetime() for t in a["times"]]),
                    )
                saved.append(a)
    log.info("Anomalies : %d détectée(s), %d nouvelle(s) alerte(s)", len(found), len(saved))
    return [{k: v for k, v in a.items() if k != "times"} | {"nb_mesures": len(a["times"])} for a in found]
