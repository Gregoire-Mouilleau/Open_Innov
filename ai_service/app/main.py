"""Service IA TechFarm (FastAPI).

Endpoints :
  GET  /health                     état du service + métriques du modèle
  POST /train/irrigation           ré-entraîne le modèle d'irrigation
  POST /run                        lance irrigation + anomalies (et enregistre en BDD)
  POST /run/irrigation             prévisions d'irrigation (option ?parcelle_id=)
  POST /run/anomalies              détection d'anomalies
  GET  /irrigation/{parcelle_id}   prévision à la volée, sans enregistrer
  POST /maladie                    diagnostic d'une photo de feuille (option parcelle_id -> alerte)
  GET  /assistant/{parcelle_id}    explication en langage simple (option ?question=)

Un planificateur interne relance /run toutes les AI_RUN_INTERVAL_MIN minutes.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from . import anomalies, assistant, db, irrigation, maladies
from .config import RUN_INTERVAL_MIN

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("techfarm.ai")


def run_all() -> dict:
    return {
        "irrigation": irrigation.run(),
        "anomalies": anomalies.run(),
    }


async def _scheduler() -> None:
    while True:
        try:
            await run_in_threadpool(run_all)
        except Exception:
            log.exception("Exécution planifiée en échec")
        await asyncio.sleep(RUN_INTERVAL_MIN * 60)


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.ensure_schema()
    await run_in_threadpool(irrigation.load_model)  # entraîne au 1er démarrage si besoin
    task = asyncio.create_task(_scheduler()) if RUN_INTERVAL_MIN > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="TechFarm AI", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    metrics = None
    if irrigation.METRICS_PATH.exists():
        metrics = json.loads(irrigation.METRICS_PATH.read_text())
    return {"status": "ok", "irrigation_model": metrics, "maladie_model": maladies.model_info(),
            "assistant_llm": bool(os.getenv("ANTHROPIC_API_KEY")), "run_interval_min": RUN_INTERVAL_MIN}


@app.post("/train/irrigation")
def train_irrigation(source: str | None = None) -> dict:
    if source not in (None, "simulation", "db"):
        raise HTTPException(400, "source doit valoir 'simulation' ou 'db'")
    try:
        return irrigation.train(source)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/run")
def run() -> dict:
    res = run_all()
    return {"irrigation": len(res["irrigation"]), "anomalies": len(res["anomalies"]), "details": res}


@app.post("/run/irrigation")
def run_irrigation(parcelle_id: int | None = None) -> list[dict]:
    return irrigation.run(parcelle_id)


@app.post("/run/anomalies")
def run_anomalies() -> list[dict]:
    return anomalies.run()


@app.get("/irrigation/{parcelle_id}")
def irrigation_live(parcelle_id: int) -> dict:
    res = irrigation.run(parcelle_id, save=False)
    if not res:
        raise HTTPException(404, "Parcelle sans capteur d'humidité du sol ou sans mesures récentes")
    return res[0]


@app.post("/maladie")
async def maladie(photo: UploadFile = File(...), parcelle_id: int | None = Form(None)) -> dict:
    data = await photo.read()
    if not data:
        raise HTTPException(400, "photo vide")
    culture = await run_in_threadpool(maladies.culture_parcelle, parcelle_id) if parcelle_id else None
    try:
        res = await run_in_threadpool(maladies.predict, data, 3, culture)
    except FileNotFoundError as exc:
        raise HTTPException(503, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(400, f"image illisible ({type(exc).__name__})") from exc
    res["alerte_creee"] = bool(parcelle_id) and await run_in_threadpool(maladies.save_alerte, parcelle_id, res)
    return res


@app.get("/assistant/{parcelle_id}")
def assistant_parcelle(parcelle_id: int, question: str | None = None) -> dict:
    res = assistant.expliquer(parcelle_id, question)
    if res is None:
        raise HTTPException(404, "Parcelle introuvable")
    return res
