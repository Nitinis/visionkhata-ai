# Debug report: "No customer in view" on Default Cam

## Root cause
The venv had `opencv-python-headless 5.1.0.95`. OpenCV 5.x has **no `cv2.CascadeClassifier`** and its `cv2/data/` folder has no Haar XML files (only `__init__.py`).
`detect_faces()` raised `AttributeError`. `analyze()` catches every error and returns `no_face`, so the UI always showed "No customer in view." No error was visible anywhere. The camera, the 3 fps loop and CORS were fine.

Secondary: even with a working cascade, the old settings missed real frames (minNeighbors=6, minSize 48, blur floor 25, std floor 12, plain equalizeHist).

## Evidence
- `cv2.__version__` = 5.1.0; `hasattr(cv2,'CascadeClassifier')` = False; `os.listdir(cv2.data.haarcascades)` = `['__init__.py','__pycache__']`.
- After pinning to 4.14.0.94: cascade loads (`empty()` False), alt / alt2 / alt_tree / default all present.
- Real webcam frame (cv2.VideoCapture(0), 640x480, face with glasses, head tilted, cut off at the bottom edge): old settings found 0 faces. New code finds 1.
- Old settings vs new (faces found, 640px, JPEG q=60 where stated):

| image / variant | old | new |
|---|---|---|
| webcam: orig, jpeg60, low-contrast, washed-out, dark, rot 12 deg | 0 on all 6 | 1 on all 6 |
| lena: orig / jpeg60 / lowcontrast / washed / dark / rot12 | 1/1/1/1/1/1 | 2/2/1/1/2/2 |
| messi: orig / jpeg60 / lowcontrast / washed / dark / rot12 | 1/0/0/1/0/0 | 1/2/1/2/1/1 |

  Note: the new settings are looser, so there are some extra detections on busy photos (lena 2, messi 2). They show as "unknown", never as a wrong match.
- Detector time on 640px frames: about 15-40 ms (first call 314 ms, warm-up).
- Live API (uvicorn 127.0.0.1:8000), webcam frame at JPEG q=0.6:
  `{"status":"ok","faces":[{"status":"unknown","confidence":0.1029,"bbox":[188,385,105,105],"face_token":"tok_YDDRGUwv...","customer":null,"family":null}],"backend":"opencv","camera_source_used":"default_cam","message":"1 face(s)."}`
  Latency: 700 ms for the first request (warm-up + DB), about 210 ms for the next one (flat grey frame, no face). Flat grey frame -> `{"status":"no_face","message":"No face found."}`.
- CORS preflight (OPTIONS /api/face/identify): Origin http://localhost:5173 -> 200, `access-control-allow-origin: http://localhost:5173`; Origin http://127.0.0.1:5173 -> 200, allow-origin `http://127.0.0.1:5173`.
- `scripts/smoke_test.py`: 34 passed, 0 failed.
- `npm run build`: OK. `mobile_app/dist` deleted afterwards.

## Files changed
- `backend/requirements.txt`: `opencv-python-headless>=4.8,<5` (5.x has no cascades). The venv was reinstalled with 4.14.0.94.
- `vision_service/face_matcher.py`: CLAHE (clip 3, 8x8) before detection; scaleFactor 1.1; minNeighbors 4; minSize = max(30, 8% of width); second pass with alt2 then alt (minNeighbors 3); third pass on the frame rotated +-15 deg; blur and per-face std rejection removed; only a whole frame with std < 5 is rejected as flat. Cascades load safely if `CascadeClassifier` is missing. InsightFace is still used first when installed. Unmatched faces are returned as "unknown" with bbox and face_token.
- `mobile_app/src/components/CustomerPanel.jsx`: red "Face API error: ..." text under the video, and a toast on the first or a changed error; `No face found.` shown from the server message, else "No customer in view."; "identify N ms" latency line; frame sent at 480px wide, JPEG 0.7 (less server work); loop stays at 165 ms with the in-flight guard; the frame is only sent when `videoWidth` is set.

## How verified
Real webcam capture plus 2 public OpenCV sample photos, the variants above, the smoke test, the live uvicorn POST and preflight, and the frontend build. Not done: opening the UI in a browser. Uvicorn was stopped afterwards.

## Limits
- Haar is demo-grade. Install `insightface` for better accuracy.
- The webcam test face was partly cut off by the frame edge. Latency in the browser was not measured.
