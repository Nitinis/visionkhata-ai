from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Product
from ..schemas import LocalProductCreate, ProductCreate, ProductOut

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("", response_model=list[ProductOut])
def list_products(q: Optional[str] = None, category: Optional[str] = None, local: Optional[bool] = None,
                  db: Session = Depends(get_db)):
    qs = db.query(Product)
    if q:
        like = f"%{q.strip()}%"
        qs = qs.filter(or_(Product.name.ilike(like), Product.label_or_barcode.ilike(like)))
    if category:
        qs = qs.filter(Product.category == category)
    if local is not None:
        qs = qs.filter(Product.is_local.is_(local))
    return qs.order_by(Product.name).all()


@router.post("", response_model=ProductOut, status_code=201)
def add_product(body: ProductCreate, db: Session = Depends(get_db)):
    code = body.label_or_barcode.strip()
    if db.query(Product).filter(Product.label_or_barcode == code).first():
        raise HTTPException(409, f"Barcode {code} already exists.")
    p = Product(name=body.name.strip(), category=body.category, price=body.price,
                label_or_barcode=code, is_local=False, stock=body.stock)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.post("/local", response_model=ProductOut, status_code=201)
def add_local(body: LocalProductCreate, db: Session = Depends(get_db)):
    if db.query(Product).filter(Product.name.ilike(body.name.strip()), Product.is_local.is_(True)).first():
        raise HTTPException(409, f"Local item '{body.name}' already exists.")
    p = Product(name=body.name.strip(), category=body.category, price=body.price,
                label_or_barcode=None, is_local=True, stock=body.stock)
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@router.get("/barcode/{code}", response_model=ProductOut)
def by_barcode(code: str, db: Session = Depends(get_db)):
    p = db.query(Product).filter(Product.label_or_barcode == code.strip()).first()
    if not p:
        raise HTTPException(404, f"No product with barcode {code}.")
    return p
