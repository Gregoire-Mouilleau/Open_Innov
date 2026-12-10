"""Tests du modèle maladies et de l'assistant (sans base de données)."""
import io
import json

import httpx
import pytest

from app import assistant, maladies

CTX = {
    "parcelle": {"nom": "P1", "culture": "Maïs", "surface_ha": 5.0, "humidite_ideale": [50, 70]},
    "dernieres_mesures": [{"type": "humidite_sol", "valeur": 44.0, "unite": "%", "heure": "10/12 09:00"}],
    "conseil_irrigation_ia": {"humidite_actuelle": 44.0, "humidite_prevue_24h": 43.0, "action": "irriguer",
                              "recommandation": "Irriguez environ 30 mm.", "created_at": "10/12 09:00"},
    "alertes_48h": [{"type": "anomalie", "severite": "critical", "message": "Capteur #3 : valeur impossible",
                     "created_at": "10/12 08:00"}],
}


def test_toutes_les_classes_ont_un_conseil():
    for cle, (culture, nom, malade, conseil) in maladies.CLASSES.items():
        assert culture and nom and conseil
        assert malade == ("healthy" not in cle)


@pytest.mark.skipif(not maladies.WEIGHTS_PATH.exists(), reason="modèle non entraîné")
def test_prediction_sur_une_image():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (256, 256), (40, 140, 40)).save(buf, format="JPEG")
    res = maladies.predict(buf.getvalue())
    assert res["culture"] in {"Maïs", "Vigne", "Pomme de terre", "Tomate"}
    assert 0 <= res["probabilite"] <= 1
    assert len(res["candidats"]) == 3


def test_resume_sans_llm_met_l_alerte_critique_en_premier():
    texte = assistant.resume_sans_llm(CTX)
    assert texte.index("valeur impossible") < texte.index("Irriguez")


def test_appel_llm_envoie_les_donnees_et_lit_la_reponse(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    vu = {}

    def handler(request: httpx.Request) -> httpx.Response:
        vu["body"] = json.loads(request.content)
        vu["headers"] = request.headers
        return httpx.Response(200, json={"content": [{"type": "text", "text": "Arrosez ce soir."}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    rep = assistant.demander_llm(CTX, "Je dois arroser ?", client=client)
    assert rep == "Arrosez ce soir."
    assert vu["headers"]["x-api-key"] == "test"
    assert "Je dois arroser ?" in vu["body"]["messages"][0]["content"]
    assert "valeur impossible" in vu["body"]["messages"][0]["content"]
