from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from vision_service import camera_sources, face_matcher

from ..database import get_db
from ..models import Customer, Family
from ..schemas import CustomerOut, FaceIdentifyIn, FaceRegisterIn, FamilyOut

router = APIRouter(prefix="/api/face", tags=["face"])


@router.post("/identify")
def identify(body: FaceIdentifyIn, db: Session = Depends(get_db)):
    src = body.camera_source if body.camera_source in camera_sources.SOURCES else "default_cam"
    frame, used, note = body.frame, src, None
    if not frame and not body.demo:
        # server-side feed (RTSP / USB) for security/shirt cams
        frame = camera_sources.grab_frame_b64(src)
        if not frame and src != "default_cam":
            used, note = "default_cam", f"{src} unavailable, using default cam."
    customers = db.query(Customer).all()
    known = [(c.id, c.face_embedding) for c in customers if c.face_embedding]
    res = face_matcher.analyze(frame, known, demo=body.demo)
    by_id = {c.id: c for c in customers}
    out = []
    for f in res["faces"]:
        c = by_id.get(f["customer_id"]) if f["customer_id"] else None
        out.append({
            "status": f["status"], "confidence": f["confidence"], "bbox": f["bbox"],
            "face_token": f["face_token"],
            "customer": CustomerOut.model_validate(c).model_dump() if c else None,
            "family": FamilyOut.model_validate(c.family).model_dump() if c else None,
        })
    return {"status": res["status"], "faces": out, "backend": res["backend"],
            "camera_source_requested": src, "camera_source_used": used,
            "message": note or res["message"]}


@router.post("/register")
def register(body: FaceRegisterIn, db: Session = Depends(get_db)):
    emb = face_matcher.token_to_embedding(body.face_token) if body.face_token else None
    if emb is None and body.demo:
        emb = face_matcher.demo_embedding(body.demo)
    if emb is None and body.frame:
        faces = face_matcher.detect_faces(face_matcher.decode_frame(body.frame))
        if faces:
            emb = max(faces, key=lambda f: f["bbox"][2] * f["bbox"][3])["embedding"]
    if emb is None:
        raise HTTPException(400, "No usable face captured. Hold still and try again.")

    fam = None
    if body.family_id:
        fam = db.get(Family, body.family_id)
        if not fam:
            raise HTTPException(404, "Family not found.")
    elif body.family_name and body.family_name.strip():
        name = body.family_name.strip()
        fam = db.query(Family).filter(Family.family_name == name).first()
        if not fam:
            fam = Family(family_name=name, phone=body.phone, total_udhaar=0.0)
            db.add(fam)
            db.flush()
    else:
        raise HTTPException(400, "Provide family_id or family_name.")
    if body.phone and not fam.phone:
        fam.phone = body.phone
    cust = Customer(family_id=fam.id, name=body.name.strip(), relation=body.relation, face_embedding=emb)
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return {"customer": CustomerOut.model_validate(cust).model_dump(),
            "family": FamilyOut.model_validate(fam).model_dump(), "message": f"{cust.name} registered."}
