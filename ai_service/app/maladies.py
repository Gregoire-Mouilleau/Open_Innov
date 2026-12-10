"""Modèle 3 — Détection de maladies sur photo de feuille.

Réseau de neurones convolutif **MobileNetV3-Small** (PyTorch / torchvision) :
léger (≈ 1,5 M de paramètres), rapide sur CPU et même sur téléphone.
Il classe une photo de feuille parmi 21 classes (maïs, vigne, pomme de terre,
tomate — saines ou malades), issues du jeu de données public PlantVillage.

Entraînement : scripts/train_maladies.py (transfer learning depuis ImageNet
quand Internet est disponible, sinon entraînement complet).
"""
from __future__ import annotations

import io
import logging
from functools import lru_cache
from pathlib import Path

log = logging.getLogger(__name__)

WEIGHTS_PATH = Path(__file__).resolve().parent.parent / "weights" / "maladie_mobilenet_v1.pt"
MODEL_NAME = "maladie_mobilenet_v1"

CONSEIL_SAIN = "Feuille saine : aucune action nécessaire. Continuez la surveillance habituelle."
CONSEIL_FONGIQUE = ("Retirez et détruisez les feuilles atteintes, évitez de mouiller le feuillage "
                    "(arrosage au pied, le matin) et aérez la culture. Demandez à votre conseiller "
                    "agricole un traitement homologué si la maladie progresse.")
CONSEIL_BACTERIEN = ("Retirez les feuilles atteintes, désinfectez les outils, évitez l'arrosage par "
                     "aspersion. Pas de traitement curatif : privilégiez des variétés résistantes.")
CONSEIL_VIRUS = ("Arrachez et détruisez les plants atteints pour limiter la contagion, luttez contre "
                 "les insectes vecteurs (aleurodes, pucerons). Aucun traitement curatif.")
CONSEIL_ACARIEN = ("Vérifiez le revers des feuilles (toiles fines). Augmentez l'humidité de l'air ; "
                   "en cas de forte attaque, demandez un traitement adapté à votre conseiller.")

# nom du dossier PlantVillage -> (culture, nom français, malade ?, conseil)
CLASSES: dict[str, tuple[str, str, bool, str]] = {
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": ("Maïs", "Cercosporiose (taches grises)", True, CONSEIL_FONGIQUE),
    "Corn_(maize)___Common_rust_": ("Maïs", "Rouille commune", True, CONSEIL_FONGIQUE),
    "Corn_(maize)___Northern_Leaf_Blight": ("Maïs", "Helminthosporiose", True, CONSEIL_FONGIQUE),
    "Corn_(maize)___healthy": ("Maïs", "Saine", False, CONSEIL_SAIN),
    "Grape___Black_rot": ("Vigne", "Black-rot", True, CONSEIL_FONGIQUE),
    "Grape___Esca_(Black_Measles)": ("Vigne", "Esca", True,
        "Maladie du bois : marquez le cep, taillez et brûlez les parties atteintes, désinfectez le sécateur. "
        "Parlez-en à votre conseiller viticole."),
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)": ("Vigne", "Brûlure des feuilles (Isariopsis)", True, CONSEIL_FONGIQUE),
    "Grape___healthy": ("Vigne", "Saine", False, CONSEIL_SAIN),
    "Potato___Early_blight": ("Pomme de terre", "Alternariose", True, CONSEIL_FONGIQUE),
    "Potato___Late_blight": ("Pomme de terre", "Mildiou", True, CONSEIL_FONGIQUE),
    "Potato___healthy": ("Pomme de terre", "Saine", False, CONSEIL_SAIN),
    "Tomato___Bacterial_spot": ("Tomate", "Gale bactérienne", True, CONSEIL_BACTERIEN),
    "Tomato___Early_blight": ("Tomate", "Alternariose", True, CONSEIL_FONGIQUE),
    "Tomato___Late_blight": ("Tomate", "Mildiou", True, CONSEIL_FONGIQUE),
    "Tomato___Leaf_Mold": ("Tomate", "Cladosporiose", True, CONSEIL_FONGIQUE),
    "Tomato___Septoria_leaf_spot": ("Tomate", "Septoriose", True, CONSEIL_FONGIQUE),
    "Tomato___Spider_mites Two-spotted_spider_mite": ("Tomate", "Acariens (tétranyques)", True, CONSEIL_ACARIEN),
    "Tomato___Target_Spot": ("Tomate", "Corynesporiose (taches cibles)", True, CONSEIL_FONGIQUE),
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": ("Tomate", "Virus TYLCV (enroulement jaune)", True, CONSEIL_VIRUS),
    "Tomato___Tomato_mosaic_virus": ("Tomate", "Virus de la mosaïque", True, CONSEIL_VIRUS),
    "Tomato___healthy": ("Tomate", "Saine", False, CONSEIL_SAIN),
}

# Normalisation ImageNet (même prétraitement que pour l'entraînement)
MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


def build_model(n_classes: int, pretrained: bool = False):
    from torch import nn
    from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

    weights = MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None
    model = mobilenet_v3_small(weights=weights)
    model.classifier[3] = nn.Linear(model.classifier[3].in_features, n_classes)
    return model


def eval_transform(size: int):
    from torchvision import transforms as T
    return T.Compose([T.Resize(int(size * 1.14)), T.CenterCrop(size), T.ToTensor(), T.Normalize(MEAN, STD)])


@lru_cache(maxsize=1)
def _load():
    import torch

    if not WEIGHTS_PATH.exists():
        raise FileNotFoundError(
            f"Poids du modèle introuvables ({WEIGHTS_PATH}). Lancez : python -m scripts.train_maladies")
    ckpt = torch.load(WEIGHTS_PATH, map_location="cpu", weights_only=False)
    model = build_model(len(ckpt["classes"]))
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, ckpt


def model_info() -> dict | None:
    try:
        _, ckpt = _load()
    except Exception:
        return None
    return {k: v for k, v in ckpt.items() if k not in ("state_dict", "classes")}


def predict(image_bytes: bytes, top_k: int = 3, culture: str | None = None) -> dict:
    """Analyse une photo de feuille. Retourne le diagnostic + les k classes les plus probables.

    Si `culture` est connue (celle de la parcelle) et fait partie des cultures du modèle,
    seules les classes de cette culture sont envisagées.
    """
    import torch
    from PIL import Image

    model, ckpt = _load()
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    x = eval_transform(ckpt["img_size"])(img).unsqueeze(0)
    with torch.no_grad():
        probs = torch.softmax(model(x), dim=1)[0]
    cultures = {CLASSES[c][0].lower() for c in ckpt["classes"]}
    if culture and culture.lower() in cultures:
        masque = torch.tensor([CLASSES[c][0].lower() == culture.lower() for c in ckpt["classes"]])
        probs = probs * masque
        probs = probs / probs.sum()
    top = torch.topk(probs, k=min(top_k, len(probs)))
    candidats = []
    for p, i in zip(top.values.tolist(), top.indices.tolist()):
        cle = ckpt["classes"][i]
        culture, nom, malade, conseil = CLASSES[cle]
        candidats.append({"classe": cle, "culture": culture, "diagnostic": nom, "malade": malade,
                          "probabilite": round(p, 4), "conseil": conseil})
    best = candidats[0]
    fiable = best["probabilite"] >= 0.6
    return {
        "modele": MODEL_NAME,
        "culture": best["culture"],
        "diagnostic": best["diagnostic"],
        "malade": best["malade"],
        "probabilite": best["probabilite"],
        "fiable": fiable,
        "conseil": best["conseil"] if fiable else
            "Diagnostic incertain : reprenez une photo nette d'une seule feuille, de près, à la lumière du jour.",
        "candidats": candidats,
    }


def culture_parcelle(parcelle_id: int) -> str | None:
    from . import db
    with db.connect() as conn:
        row = conn.execute("SELECT culture_type FROM parcelle WHERE id = %s", (parcelle_id,)).fetchone()
    return row["culture_type"] if row else None


def save_alerte(parcelle_id: int, res: dict) -> bool:
    """Crée une alerte 'maladie' si la feuille est malade avec un diagnostic fiable."""
    if not (res["malade"] and res["fiable"]):
        return False
    from . import db

    sev = "critical" if res["probabilite"] >= 0.85 else "warning"
    msg = (f"Maladie détectée sur photo ({res['culture']}) : {res['diagnostic']} "
           f"(confiance {res['probabilite'] * 100:.0f} %). {res['conseil']}")
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO alerte (parcelle_id, type, severite, valeur_declenchante, message)
               VALUES (%s, 'maladie', %s, %s, %s)""",
            (parcelle_id, sev, res["probabilite"], msg),
        )
    return True
