"""Tests unitaires (sans base de données) : python -m pytest tests"""
import numpy as np
import pandas as pd

from app.anomalies import detect
from app.irrigation import recommend
from app.simulation import generate_dataset
from app.features import FEATURES, TARGET


def test_simulation_produit_des_donnees_coherentes():
    data = generate_dataset(n_parcelles=3, days=30, seed=1)
    assert len(data) > 300
    assert set(FEATURES + [TARGET]).issubset(data.columns)
    assert data["sol_now"].between(0, 100).all()
    # la pluie prévue fait remonter le sol en moyenne
    pluie = data[data["pluie_prevue_24h"] > 5][TARGET].mean()
    sec = data[data["pluie_prevue_24h"] == 0][TARGET].mean()
    assert pluie > sec


def test_recommandation_irriguer_quand_sol_trop_sec():
    r = recommend(sol_now=48, sol_pred=44, marge=1, soil_min=50, soil_max=70, superficie_ha=2, pluie_24h=0)
    assert r["action"] in ("irriguer", "irriguer_urgent")
    assert r["eau_mm"] > 0
    assert "m³" in r["recommandation"]


def test_recommandation_attendre_si_pluie():
    r = recommend(sol_now=45, sol_pred=52, marge=1, soil_min=50, soil_max=70, superficie_ha=None, pluie_24h=12)
    assert r["action"] == "attendre_pluie"


def test_recommandation_exces_eau():
    r = recommend(sol_now=85, sol_pred=83, marge=1, soil_min=50, soil_max=70, superficie_ha=None, pluie_24h=0)
    assert r["action"] == "ne_pas_irriguer"


def _serie(n=14 * 96, cid=1, ctype="temperature", seed=0):
    rng = np.random.default_rng(seed)
    t = pd.date_range("2026-06-01", periods=n, freq="15min")
    h = t.hour + t.minute / 60
    v = 20 + 6 * np.sin((h - 9) * np.pi / 12) + rng.normal(0, 0.3, n)
    return pd.DataFrame({"time": t, "capteur_id": cid, "valeur": v, "type": ctype, "parcelle_id": 1})


def test_anomalies_detecte_pic_valeur_impossible_et_capteur_fige():
    a = _serie(cid=1)
    a.loc[a.index[-20], "valeur"] += 25          # pic
    b = _serie(cid=2, seed=1)
    b.loc[b.index[-1], "valeur"] = 999          # impossible
    c = _serie(cid=3, seed=2)
    c.loc[c.index[-14:], "valeur"] = 21.5       # figé
    df = pd.concat([a, b, c], ignore_index=True)
    res = detect(df, df["time"].max() - pd.Timedelta(hours=24))
    msgs = " | ".join(r["message"] for r in res)
    assert "#1" in msgs and "pic" in msgs
    assert "#2" in msgs and "impossible" in msgs
    assert "#3" in msgs and "figé" in msgs


def test_pas_de_fausse_alerte_sur_donnees_normales():
    df = pd.concat([_serie(cid=i, seed=i) for i in range(1, 4)], ignore_index=True)
    assert detect(df, df["time"].max() - pd.Timedelta(hours=24)) == []
