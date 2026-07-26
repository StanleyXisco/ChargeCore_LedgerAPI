# app/models/charge.py
import uuid
import enum
from sqlalchemy import Column, String, Integer, DateTime, Enum, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database import Base


class ChargeStatus(str, enum.Enum):
    pending = "pending"
    succeeded = "succeeded"
    failed = "failed"
    refunded = "refunded"
    partially_refunded = "partially_refunded"

# Explicit transition table: current status -> set of legal next statuses
CHARGE_TRANSITIONS = {
    ChargeStatus.pending: {ChargeStatus.succeeded, ChargeStatus.failed},
    ChargeStatus.succeeded: {ChargeStatus.refunded, ChargeStatus.partially_refunded},
    ChargeStatus.partially_refunded: {ChargeStatus.refunded, ChargeStatus.partially_refunded},
    ChargeStatus.failed: set(),       # terminal state, no legal transitions out
    ChargeStatus.refunded: set(),     # terminal state, no legal transitions out
}

class IllegalChargeTransition(Exception):
    """Raised when code attempts to move a charge to a status that isn't
    reachable from its current status, per CHARGE_TRANSITIONS."""
    pass

class Charge(Base):
    __tablename__ = "charges"

    def transition_to(self, new_status: ChargeStatus) -> None:
        allowed = CHARGE_TRANSITIONS.get(self.status, set())
        if new_status not in allowed:
            raise IllegalChargeTransition(
                f"Cannot transition charge {self.id} from "
                f"'{self.status.value}' to '{new_status.value}'"
            )
        self.status = new_status

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    merchant_id = Column(UUID(as_uuid=True), nullable=False)  # TODO: FK to merchants.id once auth branch adds that table

    amount = Column(Integer, nullable=False)  # in cents
    currency = Column(String(3), nullable=False, default="usd")

    status = Column(Enum(ChargeStatus), nullable=False, default=ChargeStatus.pending)

    idempotency_key = Column(String, unique=True, index=True, nullable=False)
    idempotency_request_hash = Column(String, nullable=False)
    idempotency_response_snapshot = Column(JSONB, nullable=True)

    failure_reason = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())