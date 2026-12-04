"""Server-side camera grabbing for security_cam / shirt_cam (optional)."""
from __future__ import annotations

import base64
import os

try:
    import cv2
except Exception:  # pragma: no cover
    cv2 = None

SOURCES = ("security_cam", "shirt_cam", "default_cam")
_ENV = {"security_cam": "SECURITY_CAM_URL", "shirt_cam": "SHIRT_CAM_URL"}


def configured(source: str) -> bool:
    return bool(os.getenv(_ENV.get(source, ""), "").strip())


def availability() -> dict:
    return {"security_cam": configured("security_cam"), "shirt_cam": configured("shirt_cam"), "default_cam": True}


def grab_frame_b64(source: str) -> str | None:
    """Grab one JPEG (base64) from the configured URL/index. None if unavailable."""
    if cv2 is None or not configured(source):
        return None
    url = os.getenv(_ENV[source]).strip()
    cap = None
    try:
        cap = cv2.VideoCapture(int(url) if url.isdigit() else url)
        ok, frame = cap.read()
        if not ok or frame is None:
            return None
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        return base64.b64encode(buf.tobytes()).decode() if ok else None
    except Exception:
        return None
    finally:
        if cap is not None:
            cap.release()
