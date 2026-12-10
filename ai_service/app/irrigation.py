"""Modèle 1 — Prévision des besoins en irrigation.

1. Un modèle de gradient boosting (scikit-learn) prédit l'humidité du sol dans
   24 h si l'on n'irrigue pas.
2. On compare cette prédiction à la plage idéale de la culture (table `culture`)
   pour produire une recommandation : irriguer (combien de mm / m³), attendre
   (pluie prévue) ou ne rien faire.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupShuffleSplit

from . import db
from .config import DEFAULT_SOIL_RANGE, IRRIGATION_TRAIN_SOURCE, MODEL_DIR, ROOT_DEPTH_MM
from .features import FEATURES, TARGET, build_live_features, to_matrix
from .meteo import forecast_24h
from .simulation import generate_dataset

log = logging.getLogger(__name__)

MODEL_NAME = "irrigation_predictor_v1"
MODEL_PATH = MODEL_DIR / f"{MODEL_NAME}.joblib"
METRICS_PATH = MODEL_DIR / f"{MODEL_NAME}.metrics.json"
HORIZON_H = 24
# Apport maximal conseillé en une fois (au-delà : ruissellement / pertes par drainage)
MAX_APPORT_MM = 30.0


# ─── Entraînement ─────────────────────────────────────────────────────────────

def _dataset_from_db() -> pd.DataFrame:
    """Construit un jeu d'entraînement à partir des vraies mesures (sans prévision
    météo historique : la pluie prévue est remplacée par 0, l'ET0 par Hargreaves)."""
    parcelles = _load_parcelles()
    parts = []
    for p in parcelles.itertuples():
        hourly = _hourly_measures(p.id, days=90)
        if len(hourly) < 24 * 7 or "humidite_sol" not in hourly:
            continue
        sol = hourly["humidite_sol"].interpolate(limit_direction="both")
        for t in range(24, len(hourly) - HORIZON_H, 3):
            f = build_live_features(hourly.iloc[t - 23:t + 1], {})
            if f is None:
                continue
            f[TARGET] = float(sol.iloc[t + HORIZON_H] - sol.iloc[t])
            f["groupe"] = p.id
            parts.append(f)
    return pd.DataFrame(parts)


def train(source: str | None = None) -> dict:
    source = source or IRRIGATION_TRAIN_SOURCE
    data = _dataset_from_db() if source == "db" else generate_dataset()
    if len(data) < 500:
        raise ValueError(f"Pas assez de données pour entraîner ({len(data)} exemples)")

    # Validation par parcelle : le modèle est testé sur des parcelles jamais vues
    split = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=0)
    tr, te = next(split.split(data, groups=data["groupe"]))
    X, y = data[FEATURES].to_numpy(), data[TARGET].to_numpy()

    model = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.06, max_leaf_nodes=31, random_state=0)
    model.fit(X[tr], y[tr])
    pred = model.predict(X[te])

    mae = float(np.mean(np.abs(pred - y[te])))
    mae_naif = float(np.mean(np.abs(y[te])))  # « demain = aujourd'hui »
    # erreur en dessous de laquelle se trouvent 80 % des prédictions -> marge affichée
    marge = float(np.quantile(np.abs(pred - y[te]), 0.8))

    model.fit(X, y)  # modèle final sur toutes les données
    metrics = {
        "modele": MODEL_NAME,
        "source": source,
        "entraine_le": datetime.now(timezone.utc).isoformat(),
        "nb_exemples": int(len(data)),
        "mae_points_humidite": round(mae, 3),
        "mae_baseline_persistance": round(mae_naif, 3),
        "gain_vs_baseline_pct": round(100 * (1 - mae / mae_naif), 1) if mae_naif else None,
        "marge_80pct": round(marge, 3),
    }
    joblib.dump({"model": model, "features": FEATURES, "metrics": metrics}, MODEL_PATH)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2, ensure_ascii=False))
    log.info("Modèle irrigation entraîné : %s", metrics)
    return metrics


def load_model() -> dict:
    if not MODEL_PATH.exists():
        train()
    return joblib.load(MODEL_PATH)


# ─── Lecture des données ──────────────────────────────────────────────────────

def _load_parcelles(parcelle_id: int | None = None) -> pd.DataFrame:
    sql = """
        SELECT p.id, p.nom, p.superficie_ha, p.culture_type, p.position_lat, p.position_lng,
               c.soil_min, c.soil_max
        FROM parcelle p
        LEFT JOIN culture c ON lower(c.nom) = lower(p.culture_type)
        WHERE EXISTS (
            SELECT 1 FROM kit k JOIN capteur ca ON ca.kit_id = k.id
            WHERE k.parcelle_id = p.id AND ca.type = 'humidite_sol' AND ca.actif
        )
    """
    params: list = []
    if parcelle_id is not None:
        sql += " AND p.id = %s"
        params.append(parcelle_id)
    return db.query_df(sql + " ORDER BY p.id", params)


def _hourly_measures(parcelle_id: int, hours: int | None = None, days: int | None = None) -> pd.DataFrame:
    """Moyenne horaire par type de capteur pour une parcelle (mesures non erronées)."""
    span = f"{hours} hours" if hours else f"{days} days"
    df = db.query_df(
        f"""
        SELECT date_trunc('hour', m.time) AS heure, ca.type, AVG(m.valeur)::float AS valeur
        FROM mesure m
        JOIN capteur ca ON ca.id = m.capteur_id
        JOIN kit k ON k.id = ca.kit_id
        WHERE k.parcelle_id = %s
          AND ca.type IN ('humidite_sol', 'temperature', 'humidite_air')
          AND m.time >= (SELECT MAX(time) FROM mesure) - INTERVAL '{span}'
          AND m.qualite >= 0
        GROUP BY 1, 2
        ORDER BY 1
        """,
        [parcelle_id],
    )
    if df.empty:
        return df
    return df.pivot(index="heure", columns="type", values="valeur").sort_index()


# ─── Prédiction + recommandation ──────────────────────────────────────────────

def recommend(sol_now: float, sol_pred: float, marge: float, soil_min: float, soil_max: float,
              superficie_ha: float | None, pluie_24h: float | None) -> dict:
    """Transforme une prédiction en action compréhensible par l'agriculteur."""
    cible = (soil_min + soil_max) / 2
    pluie = pluie_24h or 0.0
    if sol_now > soil_max:
        action = "ne_pas_irriguer"
        texte = (f"Sol trop humide ({sol_now:.0f} % > {soil_max:.0f} %). "
                 "N'irriguez pas : risque d'asphyxie racinaire et de maladies.")
        mm = 0.0
    elif sol_pred < soil_min:
        deficit = cible - sol_pred                      # points d'humidité à remonter
        besoin = deficit / 100 * ROOT_DEPTH_MM          # 1 point sur 30 cm = 3 mm
        mm = round(min(besoin, MAX_APPORT_MM), 1)
        action = "irriguer_urgent" if sol_pred < soil_min - 5 else "irriguer"
        texte = (f"Le sol passera à ~{sol_pred:.0f} % d'ici 24 h (seuil {soil_min:.0f} %). "
                 f"Irriguez environ {mm:.0f} mm")
        if superficie_ha:
            texte += f" (≈ {mm * 10 * float(superficie_ha):.0f} m³ pour {float(superficie_ha):g} ha)"
        texte += ", de préférence tôt le matin."
        if besoin > MAX_APPORT_MM:
            texte += f" Besoin total ≈ {besoin:.0f} mm : fractionnez en plusieurs apports."
    elif sol_now < soil_min and pluie >= 3:
        action = "attendre_pluie"
        mm = 0.0
        texte = (f"Sol sec ({sol_now:.0f} %) mais {pluie:.0f} mm de pluie prévus : "
                 f"le sol devrait remonter à ~{sol_pred:.0f} %. Attendez avant d'irriguer.")
    else:
        action = "rien"
        mm = 0.0
        texte = (f"Humidité correcte : ~{sol_pred:.0f} % prévu dans 24 h "
                 f"(plage idéale {soil_min:.0f}–{soil_max:.0f} %). Pas d'irrigation nécessaire.")
    return {"action": action, "recommandation": texte, "eau_mm": mm}


def predict_parcelle(p, bundle: dict) -> dict | None:
    hourly = _hourly_measures(int(p.id), hours=24)
    meteo = forecast_24h(p.position_lat, p.position_lng)
    feats = build_live_features(hourly, meteo) if not hourly.empty else None
    if feats is None:
        return None
    delta = float(bundle["model"].predict(to_matrix([feats]))[0])
    sol_pred = float(np.clip(feats["sol_now"] + delta, 0, 100))
    marge = bundle["metrics"]["marge_80pct"]
    soil_min = float(p.soil_min) if pd.notna(p.soil_min) else DEFAULT_SOIL_RANGE[0]
    soil_max = float(p.soil_max) if pd.notna(p.soil_max) else DEFAULT_SOIL_RANGE[1]
    reco = recommend(feats["sol_now"], sol_pred, marge, soil_min, soil_max, p.superficie_ha, meteo["pluie_24h"])
    return {
        "parcelle_id": int(p.id),
        "parcelle_nom": p.nom,
        "modele": MODEL_NAME,
        "type": "irrigation",
        "horizon_h": HORIZON_H,
        "valeur_actuelle": round(feats["sol_now"], 2),
        "valeur_predite": round(sol_pred, 2),
        "marge_erreur": round(marge, 2),
        **reco,
        "details": {
            "plage_culture": [soil_min, soil_max],
            "culture": p.culture_type,
            "meteo": meteo,
            "features": {k: round(v, 3) for k, v in feats.items()},
            "eau_mm": reco["eau_mm"],
        },
    }


def run(parcelle_id: int | None = None, save: bool = True) -> list[dict]:
    bundle = load_model()
    results = []
    for p in _load_parcelles(parcelle_id).itertuples():
        try:
            r = predict_parcelle(p, bundle)
        except Exception:
            log.exception("Prédiction irrigation impossible pour la parcelle %s", p.id)
            continue
        if r:
            results.append(r)
    if save and results:
        with db.connect() as conn, conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO prediction_ia (parcelle_id, modele, type, horizon_h, valeur_actuelle,
                       valeur_predite, marge_erreur, action, recommandation, details)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                [(r["parcelle_id"], r["modele"], r["type"], r["horizon_h"], r["valeur_actuelle"],
                  r["valeur_predite"], r["marge_erreur"], r["action"], r["recommandation"],
                  json.dumps(r["details"], ensure_ascii=False, default=str)) for r in results],
            )
    log.info("Irrigation : %d parcelle(s) analysée(s)", len(results))
    return results
