"""Multi-face detection + embedding + cosine matching. CPU only, never raises.

Backends (auto): InsightFace (if installed) -> OpenCV Haar cascade + LBP/pixel
embedding (always available) -> demo tokens ("demo:rajesh,unknown1").
The OpenCV embedding is a lightweight demo-grade descriptor, not a production
face-recognition model. Install insightface for real accuracy.
"""
from __future__ import annotations

import base64
import hashlib
import os
from typing import Any

import numpy as np

try:
    import cv2
except Exception:  # pragma: no cover
    cv2 = None

EMB_DIM = 128
MAX_WIDTH = 640
MIN_FACE = 30          # px floor (actual minSize = max(30, 8% of width))
BLUR_MIN = 25.0        # Laplacian variance floor for a face crop
DEFAULT_THRESHOLD = float(os.getenv("FACE_MATCH_THRESHOLD", "0.80"))

_cascade = None  # list once loaded
_proj = np.random.RandomState(1234).randn(EMB_DIM, 1024 + 256).astype(np.float32)
_insight = None
_insight_tried = False


def _norm(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float32)
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


# ---------- tokens ----------
def embedding_to_token(emb) -> str:
    raw = np.asarray(emb, dtype=np.float16).tobytes()
    return "tok_" + base64.urlsafe_b64encode(raw).decode()


def token_to_embedding(token: str):
    try:
        if not token or not token.startswith("tok_"):
            return None
        raw = base64.urlsafe_b64decode(token[4:].encode())
        v = np.frombuffer(raw, dtype=np.float16).astype(np.float32)
        return v.tolist() if v.size == EMB_DIM else None
    except Exception:
        return None


def demo_embedding(seed: str) -> list[float]:
    h = int(hashlib.sha256(seed.strip().lower().encode()).hexdigest()[:8], 16)
    return _norm(np.random.RandomState(h).randn(EMB_DIM)).tolist()


# ---------- image helpers ----------
def decode_frame(frame_b64: str | None):
    if not frame_b64 or cv2 is None:
        return None
    try:
        data = frame_b64.split(",", 1)[1] if frame_b64.startswith("data:") else frame_b64
        buf = np.frombuffer(base64.b64decode(data), dtype=np.uint8)
        img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        return img if img is not None and img.size else None
    except Exception:
        return None


def _resize(img):
    h, w = img.shape[:2]
    if w <= MAX_WIDTH:
        return img, 1.0
    s = MAX_WIDTH / w
    return cv2.resize(img, (MAX_WIDTH, int(h * s)), interpolation=cv2.INTER_AREA), s


def _preprocess(gray):
    """Lighting-resilient: CLAHE + gamma-free local normalisation."""
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4))
    g = clahe.apply(gray)
    g = cv2.resize(g, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
    return (g - g.mean()) / (g.std() + 1e-6)


def _lbp_hist(gray64):
    c = gray64[1:-1, 1:-1]
    code = np.zeros_like(c, dtype=np.uint8)
    shifts = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]
    for i, (dy, dx) in enumerate(shifts):
        nb = gray64[1 + dy:gray64.shape[0] - 1 + dy, 1 + dx:gray64.shape[1] - 1 + dx]
        code |= ((nb >= c).astype(np.uint8) << i)
    feats = []
    for gy in range(4):
        for gx in range(4):
            cell = code[gy * 15:(gy + 1) * 15, gx * 15:(gx + 1) * 15]
            hist, _ = np.histogram(cell, bins=16, range=(0, 256))
            feats.append(hist)
    h = np.concatenate(feats).astype(np.float32)
    return h / (h.sum() + 1e-6)


def _opencv_embedding(face_bgr) -> list[float]:
    gray = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
    pix = _preprocess(gray).flatten()  # 1024
    g64 = cv2.resize(cv2.createCLAHE(2.0, (4, 4)).apply(gray), (64, 64), interpolation=cv2.INTER_AREA)
    lbp = _lbp_hist(g64)  # 256
    vec = np.concatenate([pix / 32.0, lbp * 4.0])
    return _norm(_proj @ vec).tolist()


def _get_cascades():
    """Loaded Haar cascades [default, alt2, alt]. Needs opencv 4.x (5.x ships no cascades)."""
    global _cascade
    if _cascade is None:
        _cascade = []
        if cv2 is not None and hasattr(cv2, "CascadeClassifier"):
            for n in ("default", "alt2", "alt"):
                c = cv2.CascadeClassifier(cv2.data.haarcascades + f"haarcascade_frontalface_{n}.xml")
                if not c.empty():
                    _cascade.append(c)
    return _cascade

def _get_insight():
    global _insight, _insight_tried
    if _insight_tried:
        return _insight
    _insight_tried = True
    try:  # optional heavy backend
        from insightface.app import FaceAnalysis  # type: ignore
        fa = FaceAnalysis(providers=["CPUExecutionProvider"])
        fa.prepare(ctx_id=-1, det_size=(320, 320))
        _insight = fa
    except Exception:
        _insight = None
    return _insight


def _project_to_dim(v) -> list[float]:
    v = np.asarray(v, dtype=np.float32)
    if v.size == EMB_DIM:
        return _norm(v).tolist()
    rp = np.random.RandomState(99).randn(EMB_DIM, v.size).astype(np.float32)
    return _norm(rp @ v).tolist()


# ---------- detection ----------
def detect_faces(img) -> list[dict[str, Any]]:
    """Return [{bbox:[x,y,w,h] (original px), embedding, quality}] for ALL faces."""
    if img is None or cv2 is None:
        return []
    small, scale = _resize(img)
    out: list[dict[str, Any]] = []
    ins = _get_insight()
    if ins is not None:
        try:
            for f in ins.get(small):
                x1, y1, x2, y2 = [int(v) for v in f.bbox]
                out.append({"bbox": [int(x1 / scale), int(y1 / scale), int((x2 - x1) / scale), int((y2 - y1) / scale)],
                            "embedding": _project_to_dim(f.normed_embedding), "quality": float(f.det_score)})
            return out
        except Exception:
            pass
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    if gray.std() < 5:  # truly flat / black frame: no face possible
        return []
    rects = _haar_rects(gray)
    for (x, y, w, h) in rects:
        crop = small[max(0, y):y + h, max(0, x):x + w]
        if crop.size == 0:
            continue
        g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        sharp = float(cv2.Laplacian(cv2.resize(g, (96, 96)), cv2.CV_64F).var())
        out.append({"bbox": [int(x / scale), int(y / scale), int(w / scale), int(h / scale)],
                    "embedding": _opencv_embedding(crop), "quality": min(1.0, sharp / 200.0)})
    return out


def _haar_rects(gray):
    """CLAHE first, then default cascade; if empty try alt2/alt, then +-15deg rotations."""
    casc = _get_cascades()
    if not casc:
        return []
    g = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(gray)
    ms = max(30, int(0.08 * gray.shape[1]))
    passes = [(casc[0], 4), (casc[1] if len(casc) > 1 else casc[0], 3), (casc[-1], 3)]
    for c, nb in passes:
        r = c.detectMultiScale(g, scaleFactor=1.1, minNeighbors=nb, minSize=(ms, ms))
        if len(r):
            return [tuple(int(v) for v in x) for x in r]
    h, w = g.shape
    for ang in (15, -15):
        M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
        rot = cv2.warpAffine(g, M, (w, h))
        r = casc[0].detectMultiScale(rot, scaleFactor=1.1, minNeighbors=3, minSize=(ms, ms))
        if len(r):
            Mi = cv2.invertAffineTransform(M)
            res = []
            for (x, y, fw, fh) in r:
                cx, cy = Mi @ np.array([x + fw / 2, y + fh / 2, 1.0])
                res.append((int(cx - fw / 2), int(cy - fh / 2), int(fw), int(fh)))
            return res
    return []

def cosine(a, b) -> float:
    a, b = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
    if a.size == 0 or a.size != b.size:
        return 0.0
    d = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / d) if d > 0 else 0.0


def match_embedding(emb, known: list[tuple[int, list[float]]], threshold: float | None = None):
    """known=[(customer_id, embedding)] -> (customer_id|None, best_score)."""
    th = DEFAULT_THRESHOLD if threshold is None else threshold
    best_id, best = None, 0.0
    for cid, e in known:
        if not e:
            continue
        s = cosine(emb, e)
        if s > best:
            best_id, best = cid, s
    return (best_id if best >= th else None), round(max(best, 0.0), 4)


def analyze(frame_b64: str | None, known, demo: str | None = None, threshold: float | None = None) -> dict:
    """Main entry. Returns {status:'ok'|'no_face', faces:[...], backend, message}.

    Each face: status matched|unknown, customer_id, confidence, bbox, face_token.
    `demo` e.g. "rajesh,unknown1" produces deterministic fake faces.
    """
    try:
        raw: list[dict] = []
        backend = "opencv"
        if demo:
            backend = "demo"
            for i, name in enumerate([d for d in demo.split(",") if d.strip()]):
                raw.append({"bbox": [40 + i * 190, 60, 160, 160], "embedding": demo_embedding(name.strip()), "quality": 1.0})
        else:
            img = decode_frame(frame_b64)
            if img is None:
                return {"status": "no_face", "faces": [], "backend": backend, "message": "No readable frame."}
            raw = detect_faces(img)
            if _insight is not None:
                backend = "insightface"
        if not raw:
            return {"status": "no_face", "faces": [], "backend": backend, "message": "No face found."}
        faces = []
        for f in raw:
            cid, score = match_embedding(f["embedding"], known, threshold)
            faces.append({"status": "matched" if cid else "unknown", "customer_id": cid, "confidence": score,
                          "bbox": f["bbox"], "face_token": embedding_to_token(f["embedding"])})
        return {"status": "ok", "faces": faces, "backend": backend, "message": f"{len(faces)} face(s)."}
    except Exception as e:  # never crash the API
        return {"status": "no_face", "faces": [], "backend": "error", "message": f"Vision error: {e}"}
