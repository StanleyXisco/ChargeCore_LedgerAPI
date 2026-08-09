import pytest
from app.services.webhook_service import sign_payload
from app.services.webhook_service import sign_event_for_merchant, MissingWebhookSecret
from app.services.encryption_service import encrypt_secret
from app.models.outbox_event import OutboxEvent, OutboxStatus

def test_same_payload_and_secret_produce_identical_signatures():
    payload = {"charge_id": "abc123", "amount": 3000}
    secret = "test-secret"

    signature_one = sign_payload(payload, secret)
    signature_two = sign_payload(payload, secret)

    assert signature_one == signature_two


def test_changing_the_payload_changes_the_signature():
    original_payload = {"charge_id": "abc123", "amount": 3000}
    tampered_payload = {"charge_id": "abc123", "amount": 9999}
    secret = "test-secret"

    original_signature = sign_payload(original_payload, secret)
    tampered_signature = sign_payload(tampered_payload, secret)

    assert original_signature != tampered_signature


def test_key_order_does_not_affect_the_signature():
    payload_one = {"charge_id": "abc123", "amount": 3000}
    payload_two = {"amount": 3000, "charge_id": "abc123"}  # same data, different key order
    secret = "test-secret"

    assert sign_payload(payload_one, secret) == sign_payload(payload_two, secret)


def test_sign_event_for_merchant_round_trips_through_encryption(db_session, make_merchant):
    plaintext_secret = "whsec_test_secret_value"
    merchant = make_merchant(webhook_signing_secret_encrypted=encrypt_secret(plaintext_secret))

    event = OutboxEvent(
        event_type="refund.succeeded",
        payload={"charge_id": "abc123", "amount": 3000},
        status=OutboxStatus.pending,
    )

    actual_signature = sign_event_for_merchant(event, merchant)
    expected_signature = sign_payload(event.payload, plaintext_secret)

    assert actual_signature == expected_signature


def test_sign_event_for_merchant_raises_when_secret_missing(db_session, make_merchant):
    merchant = make_merchant()  # no webhook_signing_secret_encrypted set
    event = OutboxEvent(
        event_type="refund.succeeded",
        payload={"charge_id": "abc123", "amount": 3000},
        status=OutboxStatus.pending,
    )

    with pytest.raises(MissingWebhookSecret):
        sign_event_for_merchant(event, merchant)