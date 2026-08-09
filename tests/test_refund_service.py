import pytest
from app.models.charge import ChargeStatus
from app.services.refund_service import create_refund, RefundAmountExceedsCharge
from app.models.outbox_event import OutboxEvent, OutboxStatus


def test_refund_that_exactly_completes_charge_marks_it_refunded(db_session, make_charge, make_refund):
    charge = make_charge(status=ChargeStatus.pending, amount=5000)
    charge.transition_to(ChargeStatus.succeeded)
    make_refund(charge, amount=2000)  # $20 already refunded

    refund = create_refund(db_session, charge, amount=3000)  # remaining $30

    assert charge.status == ChargeStatus.refunded
    assert refund.charge_status_after == ChargeStatus.refunded


def test_refund_less_than_remaining_marks_charge_partially_refunded(db_session, make_charge, make_refund):
    charge = make_charge(status=ChargeStatus.pending, amount=5000)
    charge.transition_to(ChargeStatus.succeeded)
    make_refund(charge, amount=2000)  # $20 already refunded

    refund = create_refund(db_session, charge, amount=1000)  # only $10 of the remaining $30

    assert charge.status == ChargeStatus.partially_refunded
    assert refund.charge_status_after == ChargeStatus.partially_refunded


def test_refund_exceeding_remaining_amount_is_rejected(db_session, make_charge, make_refund):
    charge = make_charge(status=ChargeStatus.pending, amount=5000)
    charge.transition_to(ChargeStatus.succeeded)
    make_refund(charge, amount=2000)  # $20 already refunded, $30 remaining

    with pytest.raises(RefundAmountExceedsCharge):
        create_refund(db_session, charge, amount=4000)  # asking for $40, only $30 left

    assert charge.status == ChargeStatus.succeeded  # unchanged — the rejected attempt left no side effect

def test_create_refund_writes_an_outbox_event_in_the_same_session(db_session, make_charge, make_refund):
    charge = make_charge(status=ChargeStatus.pending, amount=5000)
    charge.transition_to(ChargeStatus.succeeded)
    make_refund(charge, amount=2000)  # $20 already refunded, $30 remaining

    create_refund(db_session, charge, amount=3000)  # exactly finishes the charge

    outbox_events = (
        db_session.query(OutboxEvent)
        .filter(OutboxEvent.event_type == "refund.succeeded")
        .all()
    )

    assert len(outbox_events) == 1
    event = outbox_events[0]
    assert event.status == OutboxStatus.pending
    assert event.payload["charge_id"] == str(charge.id)
    assert event.payload["amount"] == 3000
    assert event.payload["charge_status_after"] == "refunded"