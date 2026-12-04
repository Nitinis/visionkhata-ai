import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # makes `vision_service` importable

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from starlette.exceptions import HTTPException as StarletteHTTPException  # noqa: E402

from . import models  # noqa: E402,F401
from .database import Base, SessionLocal, engine  # noqa: E402
from .routes import billing, demo, face, families, products, vision  # noqa: E402
from .seed import seed  # noqa: E402

log = logging.getLogger("visionkhata")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed(db)
    yield


app = FastAPI(title="VisionKhata AI", version="1.0.0", lifespan=lifespan)
origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


def _err(status: int, msg: str):
    return JSONResponse(status_code=status, content={"detail": msg, "message": msg})


@app.exception_handler(StarletteHTTPException)
async def http_err(_r: Request, exc: StarletteHTTPException):
    return _err(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def val_err(_r: Request, exc: RequestValidationError):
    e = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(x) for x in e.get("loc", []) if x != "body")
    return _err(422, f"Invalid input{' (' + loc + ')' if loc else ''}: {e.get('msg', 'bad value')}")


@app.exception_handler(Exception)
async def any_err(_r: Request, exc: Exception):
    log.exception("Unhandled error")
    return _err(500, "Something went wrong on the server. Please retry.")


@app.get("/health")
def health():
    return {"status": "ok", "service": "visionkhata-ai"}


for r in (face.router, products.router, vision.router, billing.router, families.router, demo.router):
    app.include_router(r)

frontend_dist = ROOT / "mobile_app" / "dist"
if frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
