"""Prévisions météo open-meteo (pluie, ET0, température max sur 24 h)."""
from __future__ import annotations

import logging
import time

import httpx

from .config import OPEN_METEO_BASE_URL

log = logging.getLogger(__name__)
_cache: dict[tuple[float, float], tuple[float, dict]] = {}
CACHE_S = 30 * 60


def forecast_24h(lat: float | None, lng: float | None) -> dict:
    """Retourne {pluie_24h, et0_24h, temp_max_24h, source}. Valeurs None si indisponible."""
    empty = {"pluie_24h": None, "et0_24h": None, "temp_max_24h": None, "source": "indisponible"}
    if lat is None or lng is None:
        return empty
    key = (round(float(lat), 2), round(float(lng), 2))
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_S:
        return hit[1]
    try:
        r = httpx.get(
            f"{OPEN_METEO_BASE_URL}/forecast",
            params={
                "latitude": key[0],
                "longitude": key[1],
                "hourly": "precipitation,et0_fao_evapotranspiration,temperature_2m",
                "forecast_hours": 24,
                "timezone": "auto",
            },
            timeout=8,
        )
        r.raise_for_status()
        h = r.json()["hourly"]
        res = {
            "pluie_24h": float(sum(v or 0 for v in h["precipitation"][:24])),
            "et0_24h": float(sum(v or 0 for v in h["et0_fao_evapotranspiration"][:24])),
            "temp_max_24h": float(max(v for v in h["temperature_2m"][:24] if v is not None)),
            "source": "open-meteo",
        }
    except Exception as exc:  # réseau coupé, quota… on continue sans météo
        log.warning("open-meteo indisponible (%s) : prédiction sans prévision", exc)
        return empty
    _cache[key] = (time.time(), res)
    return res
