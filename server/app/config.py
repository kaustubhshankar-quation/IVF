import os
from pathlib import Path

SERVER_ROOT = Path(__file__).resolve().parent.parent
ML_DIR = SERVER_ROOT / "ml"
DATA_DIR = SERVER_ROOT / "data"
PATIENTS_DIR = DATA_DIR / "patients"
INDEX_PATH = DATA_DIR / "patients_index.json"

SECRET_KEY = os.getenv("IVF_SECRET_KEY", "ivf-dev-secret-change-me")
TOKEN_MAX_AGE_SECONDS = 60 * 60 * 12

VALID_USERS = {
    "indiraivf01": "quation01",
    "indiraivf02": "quation02",
    "indiraivf03": "quation03",
}

CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
