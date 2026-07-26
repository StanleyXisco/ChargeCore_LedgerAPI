# app/models/refund.py
import uuid
import enum
from sqlalchemy import Column, String, Integer, DateTime, Enum, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database import Base
from app.models.charge import ChargeStatus


class RefundStatus(str, enum.Enum):
    pending = "pending"
    succeeded = "succeeded"
    failed = "failed"


class Refund(Base):
    __tablename__ = "refunds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    charge_id = Column(UUID(as_uuid=True), ForeignKey("charges.id"), nullable=False)

    amount = Column(Integer, nullable=False)  # in cents

    status = Column(Enum(RefundStatus), nullable=False, default=RefundStatus.pending)

    idempotency_key = Column(String, unique=True, index=True, nullable=False)
    idempotency_request_hash = Column(String, nullable=False)
    idempotency_response_snapshot = Column(JSONB, nullable=True)

    charge_status_before = Column(Enum(ChargeStatus), nullable=False)
    charge_status_after = Column(Enum(ChargeStatus), nullable=False)

    failure_reason = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())