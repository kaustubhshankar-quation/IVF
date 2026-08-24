from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import CORS_ORIGINS, DATA_DIR, PATIENTS_DIR
from .routers import auth, patients, predict
from .services import predict as predict_svc


@asynccontextmanager
async def lifespan(app: FastAPI):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    PATIENTS_DIR.mkdir(parents=True, exist_ok=True)
    predict_svc.bootstrap_ml()
    predict_svc.warmup_models()
    yield


app = FastAPI(title="IVF Dose Prediction API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(predict.router)


@app.get("/health")
def health():
    return {"ok": True, **predict_svc.status()}
