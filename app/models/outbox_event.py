# app/models/outbox_event.py
import uuid
import enum
from sqlalchemy import Column, ForeignKey, String, Integer, DateTime, Enum, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database import Base


class OutboxStatus(str, enum.Enum):
    pending = "pending"
    delivered = "delivered"
    failed = "failed"


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    merchant_id = Column(UUID(as_uuid=True), ForeignKey("merchants.id"), nullable=False)

    event_type = Column(String, nullable=False)
    payload = Column(JSONB, nullable=False)

    status = Column(Enum(OutboxStatus), nullable=False, default=OutboxStatus.pending)
    attempts = Column(Integer, nullable=False, default=0)
    last_attempted_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    