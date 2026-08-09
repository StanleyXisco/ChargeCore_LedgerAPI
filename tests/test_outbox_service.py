import pytest
from app.models.outbox_event import OutboxEvent, OutboxStatus
from app.services.outbox_service import process_pending_events, MAX_ATTEMPTS
from app.models.merchant import Merchant


def make_outbox_event(db_session, merchant=None, **overrides):
    if merchant is None:
        merchant = Merchant(name="Test Merchant")
        db_session.add(merchant)
        db_session.commit()

    defaults = dict(
        merchant_id=merchant.id,
        event_type="refund.succeeded",
        payload={"charge_id": "test", "amount": 1000},
        status=OutboxStatus.pending,
    )
    defaults.update(overrides)
    event = OutboxEvent(**defaults)
    db_session.add(event)
    db_session.commit()
    return event


def test_pending_event_gets_delivered(db_session):
    event = make_outbox_event(db_session)

    delivered_count = process_pending_events(db_session, deliver_fn=lambda e: True)

    db_session.refresh(event)
    assert delivered_count == 1
    assert event.status == OutboxStatus.delivered
    assert event.attempts == 1
    assert event.last_attempted_at is not None


def test_failed_delivery_stays_pending_below_max_attempts(db_session):
    event = make_outbox_event(db_session)

    process_pending_events(db_session, deliver_fn=lambda e: False)

    db_session.refresh(event)
    assert event.status == OutboxStatus.pending
    assert event.attempts == 1


def test_failed_delivery_marks_failed_at_max_attempts(db_session):
    event = make_outbox_event(db_session, attempts=MAX_ATTEMPTS - 1)

    process_pending_events(db_session, deliver_fn=lambda e: False)

    db_session.refresh(event)
    assert event.status == OutboxStatus.failed
    assert event.attempts == MAX_ATTEMPTS