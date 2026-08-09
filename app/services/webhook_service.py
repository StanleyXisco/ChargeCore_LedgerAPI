# app/services/webhook_service.py
import hashlib
import hmac
import json

from app.models.merchant import Merchant
from app.models.outbox_event import OutboxEvent
from app.services.encryption_service import decrypt_secret

def sign_payload(payload: dict, secret: str) -> str:
    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    signature = hmac.new(secret.encode(), serialized, hashlib.sha256).hexdigest()
    return signature

class MissingWebhookSecret(Exception):
    """Raised when a merchant has no webhook signing secret configured yet."""
    pass


def sign_event_for_merchant(event: OutboxEvent, merchant: Merchant) -> str:
    if merchant.webhook_signing_secret_encrypted is None:
        raise MissingWebhookSecret(
            f"Merchant {merchant.id} has no webhook signing secret configured"
        )

    secret = decrypt_secret(merchant.webhook_signing_secret_encrypted)
    return sign_payload(event.payload, secret)