# app/services/outbox_service.py
import requests
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.merchant import Merchant
from app.models.outbox_event import OutboxEvent, OutboxStatus
from app.services.webhook_service import sign_event_for_merchant, MissingWebhookSecret

MAX_ATTEMPTS = 5
WEBHOOK_TIMEOUT_SECONDS = 5

def mock_deliver(event: OutboxEvent) -> bool:
    """Stand-in for actually sending a webhook to a merchant endpoint.
    Always 'succeeds' for now — real HTTP delivery is a separate branch."""
    return True


def process_pending_events(db: Session, batch_size: int = 10, deliver_fn=None) -> int:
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

        if deliver_fn is not None:
            success = deliver_fn(event)
        else:
            merchant = db.get(Merchant, event.merchant_id)
            success = deliver_webhook(event, merchant)

        if success:
            event.status = OutboxStatus.delivered
            delivered_count += 1
        elif event.attempts >= MAX_ATTEMPTS:
            event.status = OutboxStatus.failed

    db.commit()
    return delivered_count


def deliver_webhook(event: OutboxEvent, merchant: Merchant) -> bool:
    try:
        signature = sign_event_for_merchant(event, merchant)
    except MissingWebhookSecret:
        return False

    try:
        response = requests.post(
            merchant.webhook_url,
            json=event.payload,
            headers={"X-Webhook-Signature": signature},
            timeout=WEBHOOK_TIMEOUT_SECONDS,
        )
        return response.status_code == 200
    except requests.RequestException:
        return False