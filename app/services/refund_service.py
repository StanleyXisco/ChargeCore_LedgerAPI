# app/services/refund_service.py
from sqlalchemy.orm import Session
from app.models.charge import Charge, ChargeStatus
from app.models.refund import Refund, RefundStatus
from app.models.outbox_event import OutboxEvent
import uuid

class RefundAmountExceedsCharge(Exception):
    """Raised when a refund request would push total refunds past the
    original charge amount."""
    pass


def create_refund(db: Session, charge: Charge, amount: int) -> Refund:
    # Step 1: charge is passed in already looked up by the caller

    # Step 2: sum existing successful refunds against this charge
    already_refunded = (
        db.query(Refund)
        .filter(Refund.charge_id == charge.id, Refund.status == RefundStatus.succeeded)
        .with_entities(Refund.amount)
        .all()
    )
    already_refunded_total = sum(r.amount for r in already_refunded)

    total_after = already_refunded_total + amount

    # Step 3: enforce the ceiling
    if total_after > charge.amount:
        raise RefundAmountExceedsCharge(
            f"Refund of {amount} would exceed charge {charge.id}'s "
            f"remaining refundable amount"
        )

    # Step 4: decide full vs partial
    next_status = (
        ChargeStatus.refunded if total_after == charge.amount
        else ChargeStatus.partially_refunded
    )

    status_before = charge.status

    # Step 5: transition the charge (raises IllegalChargeTransition if not allowed)
    charge.transition_to(next_status)

    # Step 6: create the refund row
    # TODO: idempotency_key/idempotency_request_hash are placeholders until the
    # idempotency branch adds real caller-supplied values and request hashing.
    # A random UUID here only satisfies the NOT NULL/UNIQUE constraints so the
    # row can actually be written, it provides no real idempotency guarantee yet.
    refund = Refund(
        charge_id=charge.id,
        amount=amount,
        status=RefundStatus.succeeded,
        charge_status_before=status_before,
        charge_status_after=next_status,
        idempotency_key=f"placeholder-{uuid.uuid4()}",
        idempotency_request_hash="placeholder",
    )
    db.add(refund)

    # Step 7: write the outbox event in the same transaction as the refund itself
    outbox_event = OutboxEvent(
        merchant_id=charge.merchant_id,
        event_type="refund.succeeded",
        payload={
            "charge_id": str(charge.id),
            "amount": amount,
            "charge_status_after": next_status.value,
        },
    )
    db.add(outbox_event)

    return refund