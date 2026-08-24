# IVF Dose Prediction — React + FastAPI

Streamlit UI replaced by:

- `frontend/` — React (Vite)
- `server/` — FastAPI + original Visit-1 / Visit-N models (`server/ml`)

Patient JSON is stored in `server/data/patients/`. The original Streamlit zip remains your backup.

## Run

Terminal 1 (API):

cd "d:\OneDrive - Quation Solutions Private Limited\Desktop\IVF\server"

.\.venv\Scripts\activate
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

```bat
cd server
start.bat
```

Wait until `/health` shows `visit1_loaded: true` (first start trains forests; can take a minute).

Terminal 2 (UI):

```bat
cd frontend
start.bat
```

Open http://127.0.0.1:5173

Login (same as Streamlit): `indiraivf01` / `quation01`

## API

- POST `/auth/login`
- GET/POST `/patients`
- GET `/patients/{id}`
- POST `/predict/visit1`
- POST `/predict/visit-n`
- GET `/health`
