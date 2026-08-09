# app/services/outbox_service.py
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.outbox_event import OutboxEvent, OutboxStatus

MAX_ATTEMPTS = 5


def mock_deliver(event: OutboxEvent) -> bool:
    """Stand-in for actually sending a webhook to a merchant endpoint.
    Always 'succeeds' for now — real HTTP delivery is a separate branch."""
    return True


def process_pending_events(db: Session, batch_size: int = 10, deliver_fn=mock_deliver) -> int:
    stmt = (
        select(OutboxEvent)
        .where(OutboxEvent.status == OutboxStatus.pending)
        .order_by(OutboxEvent.created_at)
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    )
    events = db.execute(stmt).scalars().all()

    delivered_count = 0

    for event in events:
        event.attempts += 1
        event.last_attempted_at = datetime.now(timezone.utc)

        success = deliver_fn(event)

        if success:
            event.status = OutboxStatus.delivered
            delivered_count += 1
        elif event.attempts >= MAX_ATTEMPTS:
            event.status = OutboxStatus.failed
        # otherwise: leave status as pending, it'll be picked up again next run

    db.commit()
    return delivered_count