"""Simulateur de parcelles (bilan hydrique du sol) pour pré-entraîner le modèle.

Les données du seed sont aléatoires et ne suivent aucune physique : un modèle
entraîné dessus n'apprendrait rien d'utile. On génère donc un historique réaliste :
- météo journalière (saison, vagues de chaleur, épisodes de pluie) ;
- évapotranspiration (Hargreaves) modulée par la culture et le stress hydrique ;
- drainage au-delà de la capacité au champ ;
- irrigations déclenchées par l'agriculteur quand le sol devient trop sec ;
- bruit des capteurs.

Quand les vrais capteurs auront accumulé quelques semaines de données, on pourra
ré-entraîner avec AI_IRRIGATION_TRAIN_SOURCE=db.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from .config import ROOT_DEPTH_MM
from .features import FEATURES, TARGET, hargreaves_et0, season_ra


def simulate_parcelle(rng: np.random.Generator, days: int = 120) -> pd.DataFrame:
    """Simule une parcelle heure par heure. Retourne un DataFrame horaire."""
    hours = days * 24
    start_doy = int(rng.integers(60, 240))  # printemps -> fin d'été

    theta_fc = rng.uniform(65, 80)    # capacité au champ (%)
    theta_wp = rng.uniform(14, 20)    # point de flétrissement (%)
    kc = rng.uniform(0.7, 1.15)       # coefficient cultural
    seuil_irrig = rng.uniform(35, 55) # l'agriculteur irrigue sous ce seuil
    zr = ROOT_DEPTH_MM
    climat = rng.uniform(-4, 4)       # région plus chaude / plus fraîche

    storage = rng.uniform(0.5, 0.9) * theta_fc / 100 * zr
    t_anom = 0.0
    rain_left = 0.0
    irrig_left = 0.0

    rec = {k: np.zeros(hours) for k in ("sol", "sol_vrai", "temp", "hum_air", "pluie", "irrig", "et0")}
    daily_et0 = 0.0
    tmean = tamp = 0.0

    for h in range(hours):
        hod = h % 24
        if hod == 0:
            doy = start_doy + h // 24
            t_anom = 0.8 * t_anom + rng.normal(0, 1.8)
            tmean = 8 + 10 * math.sin((doy - 105) / 365 * 2 * math.pi) + 6 + climat + t_anom
            tamp = rng.uniform(6, 13)
            if rng.random() < 0.22:  # épisode pluvieux
                rain_left = rng.exponential(9)
            daily_et0 = hargreaves_et0(tmean, tmean + tamp / 2, tmean - tamp / 2, season_ra(doy))
        if hod == 6 and storage / zr * 100 < seuil_irrig and irrig_left <= 0:
            irrig_left = rng.uniform(15, 30)  # mm apportés sur ~3 h

        temp = tmean + tamp / 2 * math.sin((hod - 9) * math.pi / 12)
        rain = 0.0
        if rain_left > 0:
            rain = min(rain_left, rng.uniform(0.5, 4))
            rain_left -= rain
        irr = 0.0
        if irrig_left > 0:
            irr = min(irrig_left, 10.0)
            irrig_left -= irr

        # répartition journalière de l'ET0 (nulle la nuit)
        w = max(0.0, math.sin((hod - 6) * math.pi / 12)) / 7.6
        et0_h = daily_et0 * w
        theta = storage / zr * 100
        ks = float(np.clip((theta - theta_wp) / (0.5 * (theta_fc - theta_wp)), 0, 1))
        s_fc = theta_fc / 100 * zr
        drain = 0.08 * (storage - s_fc) if storage > s_fc else 0.0
        storage += 0.85 * rain + irr - et0_h * kc * ks - drain
        storage = float(np.clip(storage, 0.05 * zr, 0.95 * zr))

        theta = storage / zr * 100
        hum_air = np.clip(88 - 1.6 * (temp - 10) + (15 if rain > 0 else 0) + rng.normal(0, 3), 20, 100)
        rec["sol_vrai"][h] = theta
        rec["sol"][h] = theta + rng.normal(0, 0.7)
        rec["temp"][h] = temp + rng.normal(0, 0.4)
        rec["hum_air"][h] = hum_air
        rec["pluie"][h] = rain
        rec["irrig"][h] = irr
        rec["et0"][h] = et0_h

    return pd.DataFrame(rec)


def samples_from_parcelle(df: pd.DataFrame, rng: np.random.Generator, step: int = 3) -> pd.DataFrame:
    """Transforme une série horaire en exemples (features, cible) pour l'entraînement."""
    n = len(df)
    sol = df["sol"].to_numpy()
    irrig_cum = np.concatenate([[0], np.cumsum(df["irrig"].to_numpy())])
    rain_cum = np.concatenate([[0], np.cumsum(df["pluie"].to_numpy())])
    et0_cum = np.concatenate([[0], np.cumsum(df["et0"].to_numpy())])
    rows = []
    for t in range(24, n - 24, step):
        # on n'apprend que sur les périodes SANS irrigation dans les 24 h suivantes
        if irrig_cum[t + 25] - irrig_cum[t + 1] > 0:
            continue
        past = slice(t - 23, t + 1)
        pluie_reelle = rain_cum[t + 25] - rain_cum[t + 1]
        # erreur de prévision météo : multiplicative + quelques ratés
        pluie_prev = pluie_reelle * rng.lognormal(0, 0.35)
        if rng.random() < 0.08:
            pluie_prev = 0.0 if pluie_reelle > 0 else rng.exponential(4)
        et0_prev = (et0_cum[t + 25] - et0_cum[t + 1]) * rng.normal(1, 0.1)
        rows.append({
            "sol_now": sol[t],
            "sol_delta_6h": sol[t] - sol[t - 6],
            "sol_delta_24h": sol[t] - sol[t - 24],
            "temp_mean_24h": df["temp"].iloc[past].mean(),
            "temp_max_24h": df["temp"].iloc[past].max(),
            "hum_air_mean_24h": df["hum_air"].iloc[past].mean(),
            "pluie_prevue_24h": max(0.0, pluie_prev),
            "et0_prevue_24h": max(0.0, et0_prev),
            "temp_max_prevue_24h": df["temp"].iloc[t + 1:t + 25].max() + rng.normal(0, 1.2),
            TARGET: df["sol"].iloc[t + 24] - sol[t],
            "sol_vrai_24h": df["sol_vrai"].iloc[t + 24],
        })
    return pd.DataFrame(rows)


def generate_dataset(n_parcelles: int = 40, days: int = 120, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    parts = []
    for i in range(n_parcelles):
        s = samples_from_parcelle(simulate_parcelle(rng, days), rng)
        s["groupe"] = i
        parts.append(s)
    data = pd.concat(parts, ignore_index=True)
    return data[FEATURES + [TARGET, "groupe"]]
