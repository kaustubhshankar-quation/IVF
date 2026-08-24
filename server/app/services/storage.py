import json
import secrets
import string
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..config import INDEX_PATH, PATIENTS_DIR

ALPHABET = string.ascii_letters + string.digits


def generate_uuid(length: int = 10) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def _ensure_dirs() -> None:
    PATIENTS_DIR.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)


def _patient_path(patient_id: str) -> Path:
    safe = "".join(ch for ch in patient_id if ch.isalnum() or ch in ("-", "_"))
    if not safe:
        raise ValueError("Invalid patient id")
    return PATIENTS_DIR / f"{safe}.json"


def list_patient_ids() -> List[str]:
    _ensure_dirs()
    if INDEX_PATH.exists():
        try:
            data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    ids = [p.stem for p in PATIENTS_DIR.glob("*.json")]
    return ids


def _write_index(ids: List[str]) -> None:
    INDEX_PATH.write_text(json.dumps(ids, indent=2), encoding="utf-8")


def save_patient(patient_id: str, data: dict) -> None:
    _ensure_dirs()
    path = _patient_path(patient_id)
    path.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
    ids = list_patient_ids()
    if patient_id not in ids:
        ids.append(patient_id)
        _write_index(ids)


def load_patient(patient_id: str) -> Tuple[bool, Any]:
    path = _patient_path(patient_id)
    if not path.exists():
        return False, "Patient file not found"
    try:
        return True, json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return False, f"Load error: {e}"


def create_patient(patient_id: Optional[str] = None) -> str:
    pid = (patient_id or "").strip() or generate_uuid()
    ok, existing = load_patient(pid)
    if ok and existing:
        return pid
    save_patient(pid, {})
    return pid


def next_visit_number(history: dict) -> int:
    completed = [
        int(k.replace("visit", ""))
        for k in (history or {}).keys()
        if k.startswith("visit") and k[5:].isdigit()
    ]
    return max(completed) + 1 if completed else 1
