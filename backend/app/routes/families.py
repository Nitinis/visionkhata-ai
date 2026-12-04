from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Bill, Customer, Family, Settlement
from ..schemas import CustomerOut, FamilyOut, SettleIn

router = APIRouter(prefix="/api/families", tags=["families"])


def _get(db: Session, fid: int) -> Family:
    f = db.get(Family, fid)
    if not f:
        raise HTTPException(404, "Family not found.")
    return f


@router.get("", response_model=list[FamilyOut])
def list_families(db: Session = Depends(get_db)):
    return db.query(Family).order_by(Family.family_name).all()


@router.get("/{family_id}/ledger")
def ledger(family_id: int, db: Session = Depends(get_db)):
    f = _get(db, family_id)
    bills = db.query(Bill).filter(Bill.family_id == f.id, Bill.udhaar_added > 0).order_by(Bill.id.desc()).limit(50).all()
    sets = db.query(Settlement).filter(Settlement.family_id == f.id).order_by(Settlement.id.desc()).limit(50).all()
    entries = [{"type": "UDHAAR", "ref": b.id, "amount": b.udhaar_added, "bill_total": b.total_amount,
                "at": b.created_at.isoformat()} for b in bills]
    entries += [{"type": "SETTLEMENT", "ref": s.id, "amount": -s.amount, "mode": s.mode,
                 "at": s.created_at.isoformat()} for s in sets]
    entries.sort(key=lambda e: e["at"], reverse=True)
    return {"family": FamilyOut.model_validate(f).model_dump(),
            "members": [CustomerOut.model_validate(c).model_dump() for c in f.customers],
            "entries": entries}


@router.post("/{family_id}/settle-udhaar")
def settle(family_id: int, body: SettleIn, db: Session = Depends(get_db)):
    f = _get(db, family_id)
    owed = round(f.total_udhaar or 0, 2)
    if owed <= 0:
        raise HTTPException(400, "No udhaar to settle.")
    amount = round(body.amount if body.amount is not None else owed, 2)
    if amount > owed + 0.009:
        raise HTTPException(400, f"Amount exceeds udhaar balance (₹{owed}).")
    mode = body.mode.upper() if body.mode.upper() in ("CASH", "UPI") else "CASH"
    f.total_udhaar = round(owed - amount, 2)
    db.add(Settlement(family_id=f.id, amount=amount, mode=mode))
    db.commit()
    return {"family": FamilyOut.model_validate(f).model_dump(), "settled": amount,
            "message": f"₹{amount:g} settled. Balance ₹{f.total_udhaar:g}."}
