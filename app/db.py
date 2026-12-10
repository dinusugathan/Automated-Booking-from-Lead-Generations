import os
from datetime import datetime, timezone
from sqlalchemy import create_engine, String, Integer, Boolean, DateTime, Text, ForeignKey, UniqueConstraint, inspect, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///demo.db"), pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    consent: Mapped[bool] = mapped_column(Boolean, default=False)

class Lead(Base):
    __tablename__ = "leads"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    source: Mapped[str] = mapped_column(String(20))
    campaign: Mapped[str] = mapped_column(String(100))
    route: Mapped[str] = mapped_column(String(7))
    score: Mapped[int] = mapped_column(Integer)
    stage: Mapped[str] = mapped_column(String(32))
    assigned: Mapped[str] = mapped_column(String(32))
    reply: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text, default="")
    follow_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id"), unique=True)
    amount: Mapped[int] = mapped_column(Integer)  # AED fils
    currency: Mapped[str] = mapped_column(String(3), default="AED")
    expires: Mapped[datetime] = mapped_column(DateTime)
    payment: Mapped[str] = mapped_column(String(24), default="pending")
    booking: Mapped[str] = mapped_column(String(24), default="not_booked")
    provider_ref: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    booking_ref: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    fail_demo: Mapped[bool] = mapped_column(Boolean, default=False)

class Event(Base):
    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("source", "external_id"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(30))
    external_id: Mapped[str] = mapped_column(String(100))
    digest: Mapped[str] = mapped_column(String(64))
    resource_id: Mapped[str] = mapped_column(String(36))

class Outbox(Base):
    __tablename__ = "outbox"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    lead_id: Mapped[str] = mapped_column(ForeignKey("leads.id"), index=True)
    payload: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String(12), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available: Mapped[datetime] = mapped_column(DateTime, default=now)

class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    action: Mapped[str] = mapped_column(String(40))
    resource_id: Mapped[str] = mapped_column(String(36))
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

def init():
    Base.metadata.create_all(engine)
    lead_columns = {column["name"] for column in inspect(engine).get_columns("leads")}
    if "message" not in lead_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE leads ADD COLUMN message TEXT NOT NULL DEFAULT ''"))
