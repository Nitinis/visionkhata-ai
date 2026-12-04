"""Counter-frame product scanner: barcode decode -> label match -> demo fallback."""
from __future__ import annotations

import itertools
from typing import Any

try:
    import cv2
except Exception:  # pragma: no cover
    cv2 = None

from .face_matcher import decode_frame

_demo_cycle = itertools.count()


def decode_barcodes(img) -> list[str]:
    """Decode every barcode/QR in a frame. Returns [] when none (never raises)."""
    if img is None or cv2 is None:
        return []
    codes: list[str] = []
    try:
        det = cv2.barcode.BarcodeDetector()  # present in OpenCV 5 / contrib builds
        res = det.detectAndDecodeWithType(img)
        ok, texts = res[0], res[1]
        if ok and texts:
            codes += [t for t in (texts if isinstance(texts, (list, tuple)) else [texts]) if t]
    except Exception:
        pass
    try:
        txt, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
        if txt:
            codes.append(txt)
    except Exception:
        pass
    return list(dict.fromkeys(codes))


def scan(frame_b64: str | None, products: list[dict[str, Any]], code: str | None = None,
         demo: bool = False) -> dict:
    """products = [{id, name, label_or_barcode, ...}]. Returns {found, codes, matches, message, demo}."""
    try:
        by_code = {str(p["label_or_barcode"]): p for p in products if p.get("label_or_barcode")}
        codes = [code.strip()] if code and code.strip() else decode_barcodes(decode_frame(frame_b64))
        matches = [by_code[c] for c in codes if c in by_code]
        if matches:
            return {"found": True, "codes": codes, "matches": matches, "demo": False,
                    "message": f"Matched {matches[0]['name']}."}
        if demo and by_code:
            keys = sorted(by_code)
            p = by_code[keys[next(_demo_cycle) % len(keys)]]
            return {"found": True, "codes": [p["label_or_barcode"]], "matches": [p], "demo": True,
                    "message": f"Demo mode: simulated scan of {p['name']}."}
        if codes:
            return {"found": False, "codes": codes, "matches": [], "demo": False,
                    "message": f"Barcode {codes[0]} not in catalogue. Add it or search manually."}
        return {"found": False, "codes": [], "matches": [], "demo": False,
                "message": "No barcode seen. Move closer or search / tap a product."}
    except Exception as e:
        return {"found": False, "codes": [], "matches": [], "demo": False, "message": f"Scan error: {e}"}
