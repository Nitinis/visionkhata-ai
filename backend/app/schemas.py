from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProductOut(ORM):
    id: int
    name: str
    category: str
    price: float
    label_or_barcode: Optional[str] = None
    is_local: bool
    stock: float


class ProductCreate(BaseModel):
    label_or_barcode: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=160)
    category: str = "General"
    price: float = Field(gt=0)
    stock: float = Field(default=100, ge=0)


class LocalProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    category: str = "Loose"
    price: float = Field(gt=0)
    stock: float = Field(default=100, ge=0)


class FamilyOut(ORM):
    id: int
    family_name: str
    phone: Optional[str] = None
    total_udhaar: float


class CustomerOut(ORM):
    id: int
    family_id: int
    name: str
    relation: str


class FaceIdentifyIn(BaseModel):
    frame: Optional[str] = None          # base64 / data URL JPEG
    demo: Optional[str] = None           # "rajesh,unknown1" -> simulated faces
    camera_source: str = "default_cam"   # security_cam | shirt_cam | default_cam


class FaceRegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    relation: str = "Self"
    family_id: Optional[int] = None
    family_name: Optional[str] = None
    phone: Optional[str] = None
    face_token: Optional[str] = None
    frame: Optional[str] = None
    demo: Optional[str] = None


class ScanIn(BaseModel):
    frame: Optional[str] = None
    code: Optional[str] = None
    demo: bool = False


class CartLine(BaseModel):
    product_id: int
    quantity: float = Field(gt=0)


class BillCalcIn(BaseModel):
    items: list[CartLine]


class CheckoutIn(BaseModel):
    items: list[CartLine]
    customer_id: Optional[int] = None
    family_id: Optional[int] = None
    payment_mode: str
    cash_paid: float = Field(default=0, ge=0)
    upi_paid: float = Field(default=0, ge=0)
    udhaar_added: float = Field(default=0, ge=0)


class SettleIn(BaseModel):
    amount: Optional[float] = Field(default=None, gt=0)  # None => settle in full
    mode: str = "CASH"
