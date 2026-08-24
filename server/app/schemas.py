from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    token: str
    username: str


class CreatePatientRequest(BaseModel):
    patient_id: Optional[str] = None


class PatientSummary(BaseModel):
    patient_id: str


class FollicleInput(BaseModel):
    left_text: str = ""
    right_text: str = ""


class Visit1PredictRequest(BaseModel):
    patient_id: Optional[str] = None
    age: int = Field(ge=18, le=60)
    bmi: float = Field(ge=15, le=50)
    marker_choice: str = "Both"
    amh: Optional[float] = None
    afc: Optional[int] = None
    left_text: str = ""
    right_text: str = ""


class VisitNPredictRequest(BaseModel):
    patient_id: str
    visit_number: int = Field(ge=2, le=9)
    age: int = Field(ge=18, le=60)
    bmi: float = Field(ge=15, le=50)
    marker_choice: str = "Both"
    amh: Optional[float] = None
    afc: Optional[int] = None
    left_text: str = ""
    right_text: str = ""


class ProjectionGroup(BaseModel):
    size: int
    count: int
    projected: int


class ProjectionResult(BaseModel):
    left_text: str = ""
    right_text: str = ""
    left: List[ProjectionGroup] = []
    right: List[ProjectionGroup] = []
    early_scan_flag: bool = False
    day_when_first_cross_12: Optional[int] = None
    trigger_day: Optional[int] = None
    pct_over_16_final: float = 0.0


class ExtractedPrediction(BaseModel):
    rFSH: Optional[float] = None
    HMG: Optional[float] = None
    duration: Optional[int] = None
    dose_accuracy: Optional[float] = None
    duration_accuracy: Optional[float] = None
    cetrorelix: bool = False
    trigger_shot: bool = False


class PredictResponse(BaseModel):
    patient_id: str
    visit: str
    extracted: ExtractedPrediction
    message: str
    projection: ProjectionResult
    model_used: str
    history: Dict[str, Any]
    current_visit: int
