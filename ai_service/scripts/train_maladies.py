"""Entraîne le modèle de détection de maladies (MobileNetV3-Small, PyTorch).

Données : dossier au format « une sous-dossier par classe » (celui de PlantVillage,
voir scripts/download_plantvillage.py). Seules les classes connues de
app/maladies.py (CLASSES) sont utilisées.

Usage :
    python -m scripts.train_maladies --data data/plantvillage --epochs 8
Options :
    --pretrained auto|oui|non   transfer learning depuis ImageNet (auto = si Internet)
    --max-par-classe 400        limite d'images par classe (entraînement plus rapide)
    --taille 160                taille des images en pixels
"""
from __future__ import annotations

import argparse
import random
import time
from datetime import datetime, timezone
from pathlib import Path

import torch
from PIL import Image
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms as T

from app.maladies import CLASSES, MEAN, STD, WEIGHTS_PATH, build_model, eval_transform

EXTS = {".jpg", ".jpeg", ".png"}


class Photos(Dataset):
    def __init__(self, items, tf):
        self.items, self.tf = items, tf

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        img, y = self.items[i]
        return self.tf(img), y


def charger(data: Path, classes: list[str], max_par_classe: int, taille: int, seed: int):
    """Charge les images en mémoire (redimensionnées) et sépare 80 % train / 20 % validation."""
    rng = random.Random(seed)
    train, val = [], []
    pre = int(taille * 1.14)
    for y, c in enumerate(classes):
        files = sorted(p for p in (data / c).iterdir() if p.suffix.lower() in EXTS)
        rng.shuffle(files)
        files = files[:max_par_classe]
        n_val = max(1, len(files) // 5)
        for k, f in enumerate(files):
            try:
                img = Image.open(f).convert("RGB")
            except Exception:  # fichier abîmé ou incomplet : on l'ignore
                continue
            img.thumbnail((pre, pre))
            (val if k < n_val else train).append((img.copy(), y))
        print(f"  {c}: {len(files)} images")
    return train, val


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/plantvillage")
    ap.add_argument("--epochs", type=int, default=8)
    ap.add_argument("--pretrained", default="auto", choices=["auto", "oui", "non"])
    ap.add_argument("--max-par-classe", type=int, default=400)
    ap.add_argument("--taille", type=int, default=160)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    torch.manual_seed(a.seed)

    data = Path(a.data)
    classes = [c for c in CLASSES if (data / c).is_dir()]
    if len(classes) < 2:
        raise SystemExit(f"Aucune classe connue trouvée dans {data} (voir scripts/download_plantvillage.py)")
    print(f"📂 {len(classes)} classes dans {data}")
    train, val = charger(data, classes, a.max_par_classe, a.taille, a.seed)
    print(f"   {len(train)} images d'entraînement, {len(val)} de validation")

    pretrained = a.pretrained == "oui"
    if a.pretrained == "auto":
        try:
            build_model(len(classes), pretrained=True)
            pretrained = True
        except Exception as exc:
            print(f"⚠️  Poids ImageNet non téléchargeables ({type(exc).__name__}) : entraînement complet")
    model = build_model(len(classes), pretrained=pretrained)
    print(f"🧠 MobileNetV3-Small — {'transfer learning ImageNet' if pretrained else 'entraînement complet'}")

    tf_train = T.Compose([
        T.RandomResizedCrop(a.taille, scale=(0.7, 1.0)), T.RandomHorizontalFlip(), T.RandomVerticalFlip(),
        T.RandomRotation(20), T.ColorJitter(0.25, 0.25, 0.2), T.ToTensor(), T.Normalize(MEAN, STD),
    ])
    dl_train = DataLoader(Photos(train, tf_train), batch_size=a.batch, shuffle=True)
    dl_val = DataLoader(Photos(val, eval_transform(a.taille)), batch_size=64)

    lr = 1e-3 if pretrained else 3e-3
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=a.epochs * len(dl_train))
    loss_fn = nn.CrossEntropyLoss(label_smoothing=0.1)

    best = -1.0
    for ep in range(1, a.epochs + 1):
        t0 = time.time()
        model.train()
        for x, y in dl_train:
            opt.zero_grad()
            loss = loss_fn(model(x), y)
            loss.backward()
            opt.step()
            sched.step()
        model.eval()
        ok = n = 0
        with torch.no_grad():
            for x, y in dl_val:
                ok += (model(x).argmax(1) == y).sum().item()
                n += len(y)
        acc = ok / n
        print(f"  époque {ep}/{a.epochs} — précision validation {acc * 100:.1f} % ({time.time() - t0:.0f} s)")
        if acc > best:
            best = acc
            WEIGHTS_PATH.parent.mkdir(parents=True, exist_ok=True)
            torch.save({
                "state_dict": model.state_dict(),
                "classes": classes,
                "img_size": a.taille,
                "precision_validation": round(acc, 4),
                "nb_images_entrainement": len(train),
                "nb_images_validation": len(val),
                "nb_classes": len(classes),
                "pretrained_imagenet": pretrained,
                "epoques": ep,
                "entraine_le": datetime.now(timezone.utc).isoformat(),
            }, WEIGHTS_PATH)
    print(f"✅ Meilleure précision : {best * 100:.1f} % — modèle enregistré dans {WEIGHTS_PATH}")


if __name__ == "__main__":
    main()
