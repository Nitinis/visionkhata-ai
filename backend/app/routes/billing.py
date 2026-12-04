from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Bill, BillItem, Customer, Family, Product
from ..schemas import BillCalcIn, CheckoutIn

router = APIRouter(prefix="/api", tags=["billing"])
MODES = {"CASH", "UPI", "UDHAAR", "SPLIT"}


def _r(x: float) -> float:
    return round(float(x) + 1e-9, 2)


def _merge(lines):
    merged: dict[int, float] = {}
    for ln in lines:
        merged[ln.product_id] = merged.get(ln.product_id, 0) + ln.quantity
    return merged


def _price(db: Session, lines):
    if not lines:
        raise HTTPException(400, "Cart is empty.")
    rows, total = [], 0.0
    for pid, qty in _merge(lines).items():
        p = db.get(Product, pid)
        if not p:
            raise HTTPException(404, f"Product {pid} not found.")
        sub = _r(p.price * qty)
        total += sub
        rows.append((p, qty, sub))
    return rows, _r(total)


@router.post("/bill/calculate")
def calculate(body: BillCalcIn, db: Session = Depends(get_db)):
    rows, total = _price(db, body.items)
    return {"items": [{"product_id": p.id, "name": p.name, "quantity": q, "unit_price": p.price, "subtotal": s}
                      for p, q, s in rows],
            "item_count": _r(sum(q for _, q, _ in rows)), "total_amount": total}


@router.post("/checkout")
def checkout(body: CheckoutIn, db: Session = Depends(get_db)):
    mode = body.payment_mode.upper()
    if mode not in MODES:
        raise HTTPException(400, f"payment_mode must be one of {sorted(MODES)}.")
    rows, total = _price(db, body.items)
    cash, upi, udh = _r(body.cash_paid), _r(body.upi_paid), _r(body.udhaar_added)

    # single-mode shortcuts: allow client to omit amounts
    if mode != "SPLIT" and cash + upi + udh == 0:
        cash, upi, udh = {"CASH": (total, 0, 0), "UPI": (0, total, 0), "UDHAAR": (0, 0, total)}[mode]
    if mode == "CASH" and (upi or udh) or mode == "UPI" and (cash or udh) or mode == "UDHAAR" and (cash or upi):
        raise HTTPException(400, f"{mode} bill cannot carry other payment amounts. Use SPLIT.")
    if abs(_r(cash + upi + udh) - total) > 0.009:
        raise HTTPException(400, f"cash + upi + udhaar ({_r(cash + upi + udh)}) must equal total ({total}).")

    cust = fam = None
    if body.customer_id:
        cust = db.get(Customer, body.customer_id)
        if not cust:
            raise HTTPException(404, "Customer not found.")
    family_id = body.family_id or (cust.family_id if cust else None)
    if family_id:
        fam = db.get(Family, family_id)
        if not fam:
            raise HTTPException(404, "Family not found.")
        if cust and cust.family_id != fam.id:
            raise HTTPException(400, "Customer does not belong to that family.")
    if udh > 0 and not fam:
        raise HTTPException(400, "Udhaar needs a customer or family. Identify or register one first.")
    for p, q, _ in rows:
        if p.stock is not None and p.stock < q:
            raise HTTPException(400, f"Not enough stock for {p.name} (have {p.stock:g}).")

    status = "PAID" if udh == 0 else ("UDHAAR" if udh == total else "PARTIAL")
    try:
        bill = Bill(customer_id=cust.id if cust else None, family_id=fam.id if fam else None, total_amount=total,
                    cash_paid=cash, upi_paid=upi, udhaar_added=udh, payment_mode=mode, payment_status=status)
        db.add(bill)
        db.flush()
        for p, q, s in rows:
            db.add(BillItem(bill_id=bill.id, product_id=p.id, quantity=q, unit_price=p.price, subtotal=s))
            p.stock = (p.stock or 0) - q
        if udh > 0:
            fam.total_udhaar = _r((fam.total_udhaar or 0) + udh)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(500, "Checkout failed. Nothing was saved.")
    return {"bill_id": bill.id, "total_amount": total, "cash_paid": cash, "upi_paid": upi, "udhaar_added": udh,
            "payment_mode": mode, "payment_status": status,
            "family": {"id": fam.id, "family_name": fam.family_name, "total_udhaar": fam.total_udhaar} if fam else None,
            "items": [{"name": p.name, "quantity": q, "unit_price": p.price, "subtotal": s} for p, q, s in rows]}
