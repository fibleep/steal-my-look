import os
from datetime import datetime
from sqlalchemy import create_engine, Column, String, Integer, Float, Text, DateTime, LargeBinary
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import StaticPool

from app.config import get_settings

settings = get_settings()

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=settings.debug,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()




class ProductDB(Base):
    __tablename__ = "products"

    id = Column(String, primary_key=True)
    sku = Column(String, unique=True, nullable=False, index=True)
    title = Column(String, nullable=False)
    description = Column(Text)
    price = Column(Integer, nullable=False)
    currency = Column(String, default="usd")
    image_url = Column(String)
    category = Column(String, index=True)
    stripe_price_id = Column(String)
    embedding = Column(LargeBinary)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CheckoutSessionDB(Base):
    __tablename__ = "checkout_sessions"

    id = Column(String, primary_key=True)
    status = Column(String, default="pending")
    line_items_json = Column(Text)
    subtotal = Column(Integer, default=0)
    shipping_cost = Column(Integer, default=0)
    total = Column(Integer, default=0)
    currency = Column(String, default="usd")
    buyer_info_json = Column(Text)
    shipping_address_json = Column(Text)
    selected_shipping_option = Column(String)
    payment_intent_id = Column(String)
    order_id = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class OrderDB(Base):
    __tablename__ = "orders"

    id = Column(String, primary_key=True)
    checkout_session_id = Column(String)
    payment_intent_id = Column(String)
    status = Column(String, default="pending")
    total = Column(Integer)
    currency = Column(String, default="usd")
    line_items_json = Column(Text)
    buyer_info_json = Column(Text)
    shipping_address_json = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)




def init_db():
    db_path = settings.database_url.replace("sqlite:///", "")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()



init_db()
