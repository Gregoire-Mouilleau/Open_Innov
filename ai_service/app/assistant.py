"""Brique 4 — Assistant qui explique les données en langage simple.

Rassemble pour une parcelle : dernières mesures, conseil d'irrigation de l'IA,
alertes récentes (anomalies, maladies). Puis :
- si une clé ANTHROPIC_API_KEY est configurée, un grand modèle de langage (LLM,
  Claude) rédige une explication courte et répond à la question de l'agriculteur,
  en s'appuyant UNIQUEMENT sur ces données ;
- sinon, un résumé est rédigé par des règles (fonctionne hors ligne).
"""
from __future__ import annotations

import json
import logging
import os

import httpx

from . import db

log = logging.getLogger(__name__)

ANTHROPIC_URL = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com") + "/v1/messages"
LLM_MODEL = os.getenv("AI_LLM_MODEL", "claude-haiku-5-5")

SYSTEM_PROMPT = """Tu es l'assistant agronomique de TechFarm. Tu parles à un agriculteur qui n'est pas
expert en informatique. Règles :
- Réponds en français simple, en 3 à 6 phrases courtes, sans jargon technique.
- Appuie-toi UNIQUEMENT sur les données fournies (mesures, conseil d'irrigation, alertes).
  Si une information manque, dis-le simplement, n'invente rien.
- Commence par le plus important (une alerte critique, un arrosage urgent).
- Termine par l'action concrète à faire aujourd'hui, s'il y en a une.
- Pour une maladie ou un traitement, rappelle de valider avec un conseiller agricole."""


def contexte_parcelle(parcelle_id: int) -> dict | None:
    """Toutes les données utiles sur une parcelle, prêtes à être expliquées."""
    with db.connect() as conn:
        p = conn.execute(
            """SELECT p.id, p.nom, p.culture_type, p.superficie_ha, c.soil_min, c.soil_max
               FROM parcelle p LEFT JOIN culture c ON lower(c.nom) = lower(p.culture_type)
               WHERE p.id = %s""", (parcelle_id,)).fetchone()
        if not p:
            return None
        mesures = conn.execute(
            """SELECT DISTINCT ON (ca.type) ca.type, ca.unite, m.valeur::float AS valeur, m.time
               FROM mesure m JOIN capteur ca ON ca.id = m.capteur_id JOIN kit k ON k.id = ca.kit_id
               WHERE k.parcelle_id = %s AND m.qualite >= 0
                 AND m.time >= (SELECT MAX(time) FROM mesure) - INTERVAL '6 hours'
               ORDER BY ca.type, m.time DESC""", (parcelle_id,)).fetchall()
        try:
            irrigation = conn.execute(
                """SELECT valeur_actuelle::float AS humidite_actuelle, valeur_predite::float AS humidite_prevue_24h,
                          action, recommandation, created_at
                   FROM prediction_ia WHERE parcelle_id = %s AND type = 'irrigation'
                   ORDER BY created_at DESC LIMIT 1""", (parcelle_id,)).fetchone()
        except Exception:  # table pas encore créée
            conn.rollback()
            irrigation = None
        alertes = conn.execute(
            """SELECT type, severite, message, created_at FROM alerte
               WHERE parcelle_id = %s AND created_at >= now() - INTERVAL '48 hours'
               ORDER BY (severite = 'critical') DESC, created_at DESC LIMIT 8""", (parcelle_id,)).fetchall()
    return {
        "parcelle": {"nom": p["nom"], "culture": p["culture_type"], "surface_ha": _num(p["superficie_ha"]),
                     "humidite_ideale": [p["soil_min"], p["soil_max"]] if p["soil_min"] is not None else None},
        "dernieres_mesures": [{"type": m["type"], "valeur": round(m["valeur"], 1), "unite": m["unite"],
                               "heure": m["time"].strftime("%d/%m %H:%M")} for m in mesures],
        "conseil_irrigation_ia": dict(irrigation, created_at=irrigation["created_at"].strftime("%d/%m %H:%M"))
            if irrigation else None,
        "alertes_48h": [dict(a, created_at=a["created_at"].strftime("%d/%m %H:%M")) for a in alertes],
    }


def _num(v):
    return float(v) if v is not None else None


def resume_sans_llm(ctx: dict) -> str:
    """Résumé rédigé par des règles (utilisé sans clé API ou si le LLM est injoignable)."""
    p = ctx["parcelle"]
    phrases = [f"{p['nom']} ({p['culture'] or 'culture non renseignée'}) :"]
    crit = [a for a in ctx["alertes_48h"] if a["severite"] == "critical"]
    if crit:
        phrases.append(f"⚠️ {len(crit)} alerte(s) importante(s). La plus récente : {crit[0]['message']}")
    irr = ctx["conseil_irrigation_ia"]
    if irr:
        phrases.append(irr["recommandation"])
    sol = next((m for m in ctx["dernieres_mesures"] if m["type"] == "humidite_sol"), None)
    if sol and not irr:
        phrases.append(f"Humidité du sol mesurée : {sol['valeur']} %.")
    autres = [a for a in ctx["alertes_48h"] if a["severite"] != "critical"]
    if autres:
        phrases.append(f"{len(autres)} autre(s) alerte(s) à vérifier, par exemple : {autres[0]['message']}")
    if not crit and not autres:
        phrases.append("Aucune alerte sur les dernières 48 h : les capteurs fonctionnent normalement.")
    return " ".join(phrases)


def demander_llm(ctx: dict, question: str | None, client: httpx.Client | None = None) -> str:
    cle = os.getenv("ANTHROPIC_API_KEY")
    if not cle:
        raise RuntimeError("ANTHROPIC_API_KEY absente")
    demande = question or "Fais-moi le point sur cette parcelle : que dois-je faire aujourd'hui ?"
    contenu = f"Données de la parcelle (JSON) :\n{json.dumps(ctx, ensure_ascii=False, default=str)}\n\nQuestion de l'agriculteur : {demande}"
    http = client or httpx.Client(timeout=30)
    r = http.post(
        ANTHROPIC_URL,
        headers={"x-api-key": cle, "anthropic-version": "2023-06-01", "content-type": "application/json"},
        json={"model": LLM_MODEL, "max_tokens": 400, "system": SYSTEM_PROMPT,
              "messages": [{"role": "user", "content": contenu}]},
    )
    r.raise_for_status()
    return "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text").strip()


def expliquer(parcelle_id: int, question: str | None = None) -> dict | None:
    ctx = contexte_parcelle(parcelle_id)
    if ctx is None:
        return None
    source = "llm"
    try:
        texte = demander_llm(ctx, question)
    except Exception as exc:
        if os.getenv("ANTHROPIC_API_KEY"):
            log.warning("LLM indisponible (%s) : résumé par règles", exc)
        source = "regles"
        texte = resume_sans_llm(ctx)
        if question:
            texte += " (Pour répondre à des questions libres, configurez ANTHROPIC_API_KEY.)"
    return {"parcelle_id": parcelle_id, "reponse": texte, "source": source,
            "modele": LLM_MODEL if source == "llm" else "regles_v1", "donnees": ctx}
