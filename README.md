# VisionKhata AI

Dual-camera smart billing and Family Udhaar (credit) ledger for Indian kirana shops.
FastAPI + SQLAlchemy backend, OpenCV vision modules, React + Vite + Tailwind shopkeeper UI.

## Run (Windows PowerShell, from `visionkhata-ai/`)

```powershell
# Backend (port 8000)
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m app.seed
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Frontend (port 5173), new terminal
cd mobile_app
npm install
npm run dev
```

Open http://localhost:5173. API docs: http://localhost:8000/docs.

macOS/Linux: use `.venv/bin/python` instead of `.\.venv\Scripts\python`.

## Test

```powershell
backend\.venv\Scripts\python scripts\smoke_test.py                       # temp DB, safe
backend\.venv\Scripts\python scripts\smoke_test.py --url http://127.0.0.1:8000   # live server, RESETS its data
```

## Config (`.env`, see `.env.example`)

- `DATABASE_URL`: SQLite by default; PostgreSQL via `postgresql+psycopg2://...` (`pip install psycopg2-binary`).
- `SECURITY_CAM_URL`, `SHIRT_CAM_URL`: RTSP/HTTP/device index read by the backend. When unset, those modes fall back to the default webcam and the UI says so.
- `FACE_MATCH_THRESHOLD`: cosine threshold, default 0.80.
- Frontend: `mobile_app/.env` can set `VITE_API_URL` and `VITE_UPI_ID` (for the UPI QR).

## Demo without cameras

- **Demo faces** button simulates faces: seeded people are rajesh, sunita, aman (Sharma), mohan, kavita (Verma). Any other name is an unknown face you can register.
- **Upload photo** runs real detection on an image.
- **Counter Scan > Demo scan** simulates a counter barcode scan. Seeded barcodes are in `sample_data/seed_products.json`.
- **Reset demo** restores seed data.

## Vision notes (honest limits)

- Face matching uses OpenCV Haar detection with CLAHE preprocessing and a light LBP/pixel embedding compared by cosine similarity. It handles multiple faces and rejects blurry or flat crops, but it is demo-grade. Install `insightface` + `onnxruntime` and it is used automatically for much better accuracy.
- Barcodes: browser `BarcodeDetector` with `@zxing/browser` fallback; the backend also decodes barcodes from counter frames (needs an OpenCV build with `cv2.barcode`, otherwise falls back to QR + manual/search).
- Browsers only allow camera access on `localhost` or HTTPS.

## Layout

```
backend/app        FastAPI app, models, schemas, seed, routes/
vision_service/    face_matcher.py, product_scanner.py, camera_sources.py
mobile_app/        React + Vite + Tailwind UI
sample_data/       seed products and families
scripts/           smoke_test.py
```

An extra `settlements` table records Udhaar repayments for the ledger.
