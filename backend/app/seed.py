"""Idempotent seeder. Run: python -m app.seed  (from backend/)"""
import json
import sys
from pathlib import Path

from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from vision_service.face_matcher import demo_embedding  # noqa: E402

from .database import Base, SessionLocal, engine  # noqa: E402
from .models import Customer, Family, Product  # noqa: E402

DATA = ROOT / "sample_data"


def seed(db: Session) -> dict:
    added = {"products": 0, "families": 0, "customers": 0}
    for p in json.loads((DATA / "seed_products.json").read_text(encoding="utf-8-sig")):
        code = p.get("label_or_barcode")
        q = db.query(Product)
        exists = q.filter(Product.label_or_barcode == code).first() if code else q.filter(
            Product.name == p["name"], Product.is_local.is_(True)).first()
        if not exists:
            db.add(Product(**p))
            added["products"] += 1
    for f in json.loads((DATA / "seed_families.json").read_text(encoding="utf-8-sig")):
        fam = db.query(Family).filter(Family.family_name == f["family_name"]).first()
        if not fam:
            fam = Family(family_name=f["family_name"], phone=f.get("phone"), total_udhaar=f.get("total_udhaar", 0.0))
            db.add(fam)
            db.flush()
            added["families"] += 1
        for m in f.get("members", []):
            if not db.query(Customer).filter(Customer.family_id == fam.id, Customer.name == m["name"]).first():
                db.add(Customer(family_id=fam.id, name=m["name"], relation=m["relation"],
                                face_embedding=demo_embedding(m["demo_face"])))
                added["customers"] += 1
    db.commit()
    return added


def reset_and_seed() -> dict:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        return seed(db)


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as s:
        print("Seeded:", seed(s))
