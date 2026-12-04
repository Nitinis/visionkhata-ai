from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from .database import Base


def _now():
    return datetime.now(timezone.utc)


class Family(Base):
    __tablename__ = "families"
    id = Column(Integer, primary_key=True)
    family_name = Column(String(120), unique=True, nullable=False)
    phone = Column(String(20), nullable=True)
    total_udhaar = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime, default=_now)
    customers = relationship("Customer", back_populates="family", cascade="all, delete-orphan")


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True)
    family_id = Column(Integer, ForeignKey("families.id"), nullable=False)
    name = Column(String(120), nullable=False)
    relation = Column(String(30), default="Self")
    face_embedding = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=_now)
    family = relationship("Family", back_populates="customers")


class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    name = Column(String(160), nullable=False)
    category = Column(String(60), default="General")
    price = Column(Float, nullable=False)
    label_or_barcode = Column(String(64), unique=True, nullable=True)
    is_local = Column(Boolean, default=False)
    stock = Column(Float, default=100)


class Bill(Base):
    __tablename__ = "bills"
    id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=True)
    family_id = Column(Integer, ForeignKey("families.id"), nullable=True)
    total_amount = Column(Float, nullable=False)
    cash_paid = Column(Float, default=0.0)
    upi_paid = Column(Float, default=0.0)
    udhaar_added = Column(Float, default=0.0)
    payment_mode = Column(String(10), nullable=False)  # CASH UPI UDHAAR SPLIT
    payment_status = Column(String(10), nullable=False)  # PAID UDHAAR PARTIAL
    created_at = Column(DateTime, default=_now)
    items = relationship("BillItem", back_populates="bill", cascade="all, delete-orphan")


class BillItem(Base):
    __tablename__ = "bill_items"
    id = Column(Integer, primary_key=True)
    bill_id = Column(Integer, ForeignKey("bills.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Float, nullable=False)
    unit_price = Column(Float, nullable=False)
    subtotal = Column(Float, nullable=False)
    bill = relationship("Bill", back_populates="items")
    product = relationship("Product")


class Settlement(Base):
    """Extra table: records Udhaar repayments so the ledger is auditable."""
    __tablename__ = "settlements"
    id = Column(Integer, primary_key=True)
    family_id = Column(Integer, ForeignKey("families.id"), nullable=False)
    amount = Column(Float, nullable=False)
    mode = Column(String(10), default="CASH")
    created_at = Column(DateTime, default=_now)
