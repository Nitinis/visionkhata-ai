from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from vision_service import camera_sources, product_scanner

from ..database import get_db
from ..models import Product
from ..schemas import ProductOut, ScanIn

router = APIRouter(prefix="/api/vision", tags=["vision"])


@router.get("/cameras")
def cameras():
    return {"sources": camera_sources.availability()}


@router.post("/scan-product")
def scan_product(body: ScanIn, db: Session = Depends(get_db)):
    prods = [ProductOut.model_validate(p).model_dump() for p in db.query(Product).all()]
    res = product_scanner.scan(body.frame, prods, code=body.code, demo=body.demo)
    return res
