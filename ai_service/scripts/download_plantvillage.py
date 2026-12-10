"""Télécharge un échantillon du jeu de données PlantVillage (photos de feuilles).

Seules les classes utilisées par TechFarm (maïs, vigne, pomme de terre, tomate)
sont récupérées, avec au plus N images par classe. Nécessite git.

Usage : python -m scripts.download_plantvillage --par-classe 400 --dest data/plantvillage
Puis  : python -m scripts.train_maladies --data data/plantvillage/raw/color
Source : https://github.com/spMohanty/PlantVillage-Dataset (licence CC BY-SA 3.0)
"""
from __future__ import annotations

import argparse
import random
import subprocess
from collections import defaultdict
from pathlib import Path

from app.maladies import CLASSES

REPO = "https://github.com/spMohanty/PlantVillage-Dataset.git"


def git(*args, cwd=None):
    subprocess.run(["git", *args], cwd=cwd, check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default="data/plantvillage")
    ap.add_argument("--par-classe", type=int, default=400)
    a = ap.parse_args()
    dest = Path(a.dest)
    if not dest.exists():
        print("📥 Récupération de la liste des images (sans les télécharger)...")
        git("clone", "--filter=blob:none", "--no-checkout", "--depth", "1", REPO, str(dest))
    out = subprocess.run(["git", "ls-tree", "-r", "--name-only", "HEAD", "raw/color/"],
                         cwd=dest, check=True, capture_output=True, text=True).stdout.splitlines()
    par_classe = defaultdict(list)
    for f in out:
        parts = f.split("/")
        if len(parts) == 4 and parts[2] in CLASSES:
            par_classe[parts[2]].append(f)
    rng = random.Random(0)
    choix = []
    for c, files in sorted(par_classe.items()):
        rng.shuffle(files)
        choix += files[:a.par_classe]
    print(f"📥 Téléchargement de {len(choix)} images ({len(par_classe)} classes)... (quelques minutes)")
    liste = dest / "selection.txt"
    liste.write_text("\n".join(choix) + "\n", encoding="utf-8")
    git("checkout", "HEAD", f"--pathspec-from-file={liste.name}", cwd=dest)
    print(f"✅ Images dans {dest / 'raw' / 'color'}")


if __name__ == "__main__":
    main()
