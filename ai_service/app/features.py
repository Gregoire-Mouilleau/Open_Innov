"""Variables d'entrée (features) partagées entre l'entraînement et la prédiction.

Le modèle d'irrigation prédit la variation d'humidité du sol dans les 24 h
à venir **si on n'irrigue pas**, à partir de :
- l'état actuel du sol et sa tendance récente (capteurs IoT) ;
- la météo des dernières 24 h (capteurs IoT) ;
- la météo prévue sur les 24 h suivantes (open-meteo).
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

FEATURES = [
    "sol_now",              # humidité du sol actuelle (%)
    "sol_delta_6h",         # variation sur les 6 dernières heures (points de %)
    "sol_delta_24h",        # variation sur les 24 dernières heures
    "temp_mean_24h",        # température moyenne passée (°C)
    "temp_max_24h",
    "hum_air_mean_24h",     # humidité de l'air moyenne passée (%)
    "pluie_prevue_24h",     # pluie prévue sur 24 h (mm)
    "et0_prevue_24h",       # évapotranspiration de référence prévue (mm)
    "temp_max_prevue_24h",  # température max prévue (°C)
]
TARGET = "delta_sol_24h"


def hargreaves_et0(tmean: float, tmax: float, tmin: float, ra_mm: float = 12.0) -> float:
    """ET0 journalière (mm/j), formule de Hargreaves simplifiée.

    `ra_mm` = rayonnement extraterrestre exprimé en mm d'eau équivalent
    (≈ 4 en hiver, ≈ 16 en été sous nos latitudes).
    """
    spread = max(tmax - tmin, 0.0)
    return max(0.0, 0.0023 * ra_mm * (tmean + 17.8) * math.sqrt(spread))


def season_ra(day_of_year: int) -> float:
    """Rayonnement extraterrestre approximatif (mm/j) selon le jour de l'année (France)."""
    return 10.0 + 6.0 * math.sin((day_of_year - 80) / 365.0 * 2 * math.pi)


def build_live_features(hourly: pd.DataFrame, forecast: dict) -> dict | None:
    """Construit les features à partir des mesures horaires d'une parcelle.

    `hourly` : DataFrame indexé par heure, colonnes humidite_sol / temperature /
    humidite_air (les deux dernières peuvent manquer).
    `forecast` : dict avec pluie_24h, et0_24h, temp_max_24h (peut contenir None).
    """
    if "humidite_sol" not in hourly or hourly["humidite_sol"].dropna().empty:
        return None
    sol = hourly["humidite_sol"].interpolate(limit_direction="both")
    now = sol.iloc[-1]

    def delta(hours: int) -> float:
        if len(sol) <= hours:
            return float(now - sol.iloc[0])
        return float(now - sol.iloc[-1 - hours])

    temp = hourly.get("temperature")
    hum = hourly.get("humidite_air")
    temp_mean = float(temp.mean()) if temp is not None and temp.notna().any() else 18.0
    temp_max = float(temp.max()) if temp is not None and temp.notna().any() else temp_mean + 5
    temp_min = float(temp.min()) if temp is not None and temp.notna().any() else temp_mean - 5
    hum_mean = float(hum.mean()) if hum is not None and hum.notna().any() else 65.0

    tmax_prev = forecast.get("temp_max_24h")
    if tmax_prev is None:
        tmax_prev = temp_max
    et0 = forecast.get("et0_24h")
    if et0 is None:
        doy = pd.Timestamp(hourly.index[-1]).dayofyear
        et0 = hargreaves_et0(temp_mean, temp_max, temp_min, season_ra(doy))
    pluie = forecast.get("pluie_24h") or 0.0

    return {
        "sol_now": float(now),
        "sol_delta_6h": delta(6),
        "sol_delta_24h": delta(24),
        "temp_mean_24h": temp_mean,
        "temp_max_24h": temp_max,
        "hum_air_mean_24h": hum_mean,
        "pluie_prevue_24h": float(pluie),
        "et0_prevue_24h": float(et0),
        "temp_max_prevue_24h": float(tmax_prev),
    }


def to_matrix(rows: list[dict]) -> np.ndarray:
    return np.array([[r[f] for f in FEATURES] for r in rows], dtype=float)
