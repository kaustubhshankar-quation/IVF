from fastapi import APIRouter, Depends, HTTPException

from ..auth import get_current_user
from ..schemas import PredictResponse, Visit1PredictRequest, VisitNPredictRequest
from ..services import predict as predict_svc
from ..services import storage

router = APIRouter(prefix="/predict", tags=["predict"])


def _response(pid, visit_key, extracted, message, projection, history, model_used) -> PredictResponse:
    return PredictResponse(
        patient_id=pid,
        visit=visit_key,
        extracted=extracted,
        message=message,
        projection=projection,
        model_used=model_used,
        history=history,
        current_visit=storage.next_visit_number(history),
    )


@router.post("/visit1", response_model=PredictResponse)
def predict_visit1(body: Visit1PredictRequest, username: str = Depends(get_current_user)):
    pid = storage.create_patient(body.patient_id)
    ok, history = storage.load_patient(pid)
    history = history if ok else {}
    try:
        extracted, message, projection, visit_data, model_used = predict_svc.run_visit1(
            age=body.age,
            bmi=body.bmi,
            marker_choice=body.marker_choice,
            amh=body.amh,
            afc=body.afc,
            left_text=body.left_text,
            right_text=body.right_text,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    history = dict(history or {})
    history["visit1"] = visit_data
    storage.save_patient(pid, history)
    return _response(pid, "visit1", extracted, message, projection, history, model_used)


@router.post("/visit-n", response_model=PredictResponse)
def predict_visit_n(body: VisitNPredictRequest, username: str = Depends(get_current_user)):
    ok, history = storage.load_patient(body.patient_id)
    if not ok:
        raise HTTPException(status_code=404, detail=str(history))
    history = history or {}
    if "visit1" not in history:
        raise HTTPException(status_code=400, detail="Complete Visit 1 first")
    try:
        extracted, message, projection, visit_data, model_used = predict_svc.run_visitn(
            visit_number=body.visit_number,
            history=history,
            age=body.age,
            bmi=body.bmi,
            marker_choice=body.marker_choice,
            amh=body.amh,
            afc=body.afc,
            left_text=body.left_text,
            right_text=body.right_text,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    history = dict(history)
    history[f"visit{body.visit_number}"] = visit_data
    storage.save_patient(body.patient_id, history)
    return _response(body.patient_id, f"visit{body.visit_number}", extracted, message, projection, history, model_used)
