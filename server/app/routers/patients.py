import csv
import io
import json
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from ..auth import get_current_user
from ..schemas import CreatePatientRequest
from ..services import storage

router = APIRouter(prefix="/patients", tags=["patients"])


def flatten_history(history: dict) -> List[Dict[str, Any]]:
    rows = []
    if not history:
        return rows
    keys = sorted(
        history.keys(),
        key=lambda x: int(x.replace("visit", "")) if x.startswith("visit") and x[5:].isdigit() else x,
    )
    for k in keys:
        v = history.get(k, {})
        marker = v.get("amh_or_afc", {}) or {}
        rFSH = v.get("dose_rFSH")
        HMG = v.get("dose_HMG")
        dur = v.get("duration")
        dose_parts = []
        if rFSH is not None:
            dose_parts.append(f"rFSH: {rFSH} IU/day")
        if HMG is not None:
            dose_parts.append(f"HMG: {HMG} IU/day")
        if dur is not None:
            dose_parts.append(f"{dur} days")
        rows.append(
            {
                "visit": k,
                "age": v.get("age"),
                "bmi": v.get("bmi"),
                "amh": marker.get("AMH"),
                "afc": marker.get("AFC"),
                "left_sizes": json.dumps(v.get("left_sizes", [])),
                "left_counts": json.dumps(v.get("left_counts", [])),
                "right_sizes": json.dumps(v.get("right_sizes", [])),
                "right_counts": json.dumps(v.get("right_counts", [])),
                "dose_rFSH": v.get("dose_rFSH"),
                "dose_HMG": v.get("dose_HMG"),
                "dose_summary": "; ".join(dose_parts) if dose_parts else None,
                "duration": dur,
                "cetrorelix": v.get("cetrorelix"),
                "trigger_shot": v.get("trigger_shot", False),
            }
        )
    return rows


@router.get("")
def list_patients(username: str = Depends(get_current_user)):
    return {"patient_ids": storage.list_patient_ids(), "username": username}


@router.post("")
def create_patient(body: CreatePatientRequest, username: str = Depends(get_current_user)):
    pid = storage.create_patient(body.patient_id)
    ok, data = storage.load_patient(pid)
    return {
        "patient_id": pid,
        "history": data if ok else {},
        "current_visit": storage.next_visit_number(data if ok else {}),
        "created_by": username,
    }


@router.get("/{patient_id}")
def get_patient(patient_id: str, username: str = Depends(get_current_user)):
    ok, data = storage.load_patient(patient_id)
    if not ok:
        raise HTTPException(status_code=404, detail=str(data))
    return {
        "patient_id": patient_id,
        "history": data or {},
        "current_visit": storage.next_visit_number(data or {}),
        "username": username,
        "preview": flatten_history(data or {}),
    }


@router.get("/{patient_id}/export-csv")
def export_csv(patient_id: str, username: str = Depends(get_current_user)):
    ok, data = storage.load_patient(patient_id)
    if not ok:
        raise HTTPException(status_code=404, detail=str(data))
    rows = flatten_history(data or {})
    buf = io.StringIO()
    if rows:
        writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    else:
        buf.write("")
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{patient_id}_history.csv"'},
    )
