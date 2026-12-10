"""Configuration du service IA (lue depuis les variables d'environnement)."""
from __future__ import annotations

import os
from pathlib import Path


def _database_url() -> str:
    """URL Postgres.

    Si POSTGRES_USER est défini (cas docker-compose avec env_file), on construit
    l'URL à partir des variables POSTGRES_* : ça permet de surcharger seulement
    POSTGRES_HOST=postgres dans le compose. Sinon on utilise DATABASE_URL.
    """
    user = os.getenv("POSTGRES_USER")
    if user:
        pwd = os.getenv("POSTGRES_PASSWORD", "")
        host = os.getenv("POSTGRES_HOST", "localhost")
        port = os.getenv("POSTGRES_PORT", "5432")
        db = os.getenv("POSTGRES_DB", "techfarm")
        return f"postgresql://{user}:{pwd}@{host}:{port}/{db}"
    return os.getenv("DATABASE_URL", "postgresql://techfarm@localhost:5432/techfarm")


DATABASE_URL = _database_url()

# Dossier où sont sauvegardés les modèles entraînés (.joblib) + métriques
MODEL_DIR = Path(os.getenv("AI_MODEL_DIR", Path(__file__).resolve().parent.parent / "models"))
MODEL_DIR.mkdir(parents=True, exist_ok=True)

# Fréquence d'exécution automatique (minutes). 0 = désactivé.
RUN_INTERVAL_MIN = int(os.getenv("AI_RUN_INTERVAL_MIN", "60"))

# Source d'entraînement du modèle d'irrigation : "simulation" ou "db"
IRRIGATION_TRAIN_SOURCE = os.getenv("AI_IRRIGATION_TRAIN_SOURCE", "simulation")

# Profondeur racinaire utilisée pour convertir % d'humidité -> mm d'eau
ROOT_DEPTH_MM = float(os.getenv("AI_ROOT_DEPTH_MM", "300"))

# Fenêtre analysée par la détection d'anomalies (heures)
ANOMALY_WINDOW_H = int(os.getenv("AI_ANOMALY_WINDOW_H", "24"))
# Historique utilisé pour apprendre le comportement « normal » (jours)
ANOMALY_HISTORY_DAYS = int(os.getenv("AI_ANOMALY_HISTORY_DAYS", "14"))
# Marquer les mesures anormales avec qualite = 0 dans la table mesure
ANOMALY_FLAG_MESURES = os.getenv("AI_ANOMALY_FLAG_MESURES", "true").lower() == "true"

OPEN_METEO_BASE_URL = os.getenv("OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1")

# Bornes physiques par type de capteur (mêmes valeurs que scripts/refresh-data.ts)
CAPTEUR_BOUNDS: dict[str, tuple[float, float]] = {
    "temperature": (-10, 50),
    "humidite_air": (0, 100),
    "humidite_sol": (0, 100),
    "vent": (0, 150),
    "luminosite": (0, 130000),
    "ph": (3, 10),
    "qualite_air": (0, 10),
    "debit_eau": (0, 100),
}

# Plage d'humidité du sol par défaut si la culture de la parcelle est inconnue
DEFAULT_SOIL_RANGE = (40.0, 70.0)
