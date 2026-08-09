# Build Log: background_jobs_and_webhooks

## What this branch built

This branch replaced the mocked delivery from the outbox pattern branch
with real webhook delivery: signed, authenticated, and time bounded
outbound HTTP calls to a merchant's own endpoint.

Specifically, this branch includes:

* An encryption service with `encrypt_secret` and `decrypt_secret`,
  built on Fernet symmetric encryption, using an encryption key held
  outside the database entirely, in an environment variable, the same
  pattern already used for database credentials.
* A `webhook_signing_secret_encrypted` field on `Merchant`, storing each
  merchant's webhook signing secret encrypted at rest, recoverable only
  with the separate encryption key.
* A `webhook_url` field on `Merchant`, the destination for real delivery.
* A `merchant_id` foreign key added to `OutboxEvent`, giving every event a
  real, structural link to the merchant it belongs to, distinct from the
  self contained payload, which describes content rather than routing.
* `sign_payload`, computing an HMAC SHA two fifty six signature over a
  deterministic, key sorted JSON serialization of an event's payload.
* `sign_event_for_merchant`, tying together secret decryption and
  signature computation for a specific event and merchant, raising a
  distinct error when a merchant has no signing secret configured yet.
* `deliver_webhook`, sending the actual signed request to a merchant's
  webhook URL with an explicit outbound timeout, returning false rather
  than raising on either a missing secret or any request failure, so
  every failure mode feeds the same retry logic already built in the
  outbox branch.
* `process_pending_events` updated to look up each event's merchant and
  use real delivery by default, while still accepting an injected
  delivery function for deterministic testing.

## Key decisions and the reasoning behind them

**The webhook signing secret is encrypted, not hashed.** Unlike an API
key, which only ever needs to be checked against a stored value, a
signing secret needs to be read back in full, every time an event is
signed. Hashing is deliberately one way and cannot serve this purpose.
Encryption, with the decryption key held separately from the database,
gives the same at rest protection while remaining usable.

**This is a deliberately simplified version of real secret management.**
Production systems typically use envelope encryption through a dedicated
key management service, where a master key protects per record data keys
and can be rotated independently of re-encrypting existing data. This
branch uses one static encryption key directly, which is an honest,
scoped simplification appropriate to this project, not a mistake, but it
means key rotation is not supported and would require a real migration if
ever needed.

**The payload is signed as a deterministic, key sorted JSON string, not
signed as a Python object.** HMAC operates on bytes, not on in memory data
structures, and the exact same logical data can serialize to different
byte sequences depending on key order and formatting. Sorting keys and
fixing the separator format guarantees identical bytes, and therefore
identical signatures, regardless of when or where the serialization
happens, which is essential since the merchant's server must independently
recompute the same signature to verify it.

**A fast hash, SHA two fifty six, is used inside HMAC, the same reasoning
as API key hashing.** HMAC's security comes from the secret being unknown
to anyone but the two parties, not from the hash function being slow. A
slow hash would only cost performance here without adding real protection.

**Merchant routing information lives as a real foreign key on
OutboxEvent, not inside the payload.** The payload was designed to be a
frozen snapshot of content that might go stale. Knowing which merchant an
event belongs to is not content that changes, it is structural routing
information every event genuinely requires to function, which is why it
belongs as its own column rather than being folded into the same JSON
blob as everything else.

**Every outbound webhook call has an explicit timeout.** Without one, a
single unresponsive merchant endpoint would block the entire delivery
worker indefinitely, stalling every other pending event behind it,
regardless of which merchant they belonged to. A bounded timeout ensures
one badly behaved endpoint can only ever fail its own delivery attempt,
never stall the batch.

**Every real failure mode, missing secret or request failure, returns
false rather than raising.** The retry and failure ceiling logic already
built in the outbox pattern branch was designed around a single signal,
did delivery succeed or not. Keeping that contract meant no changes were
needed to the retry mechanism itself when real failure modes were
introduced, they simply feed the same logic that mocked failures already
exercised.

## Honest limitations

* Key management for the webhook signing secret has no endpoint. A
  merchant's secret and webhook URL currently have to be set directly, the
  same deferred scope as API key creation and rotation from the auth
  branch.
* Encryption uses a single static key with no rotation support. Rotating
  it later would require re-encrypting every stored secret, a real
  migration this project does not currently plan for.
* Real HTTP delivery itself is not directly tested. The signing
  integration, the encryption round trip, and the delivery bookkeeping are
  all tested directly, but an actual successful or failed HTTP request
  against a real or mocked server has not been exercised, that would
  require standing up a test HTTP server or mocking the requests library,
  genuinely more setup than exists in this branch.
* At least once delivery is still not documented anywhere a merchant
  integrating against this API would actually see it, since there is no
  public facing documentation surface yet.

## Test strategy

Tests reuse the same test database and transaction rollback isolation
established in the data model branch. The signing function is tested for
determinism, for correctly changing output when the payload changes, and
for being unaffected by key order, directly proving the property the
merchant's own verification depends on. A full round trip test encrypts a
known secret, stores it, and confirms that decrypting and signing through
the real integration function produces the exact same signature as
signing directly with the known plaintext, catching any silent corruption
in the encryption layer. Delivery bookkeeping tests continue to use an
injected delivery function, now updated to account for the required
merchant relationship, keeping the retry and failure ceiling tests fully
deterministic.

## Status

This branch is complete and ready to open as a pull request against main.
The next branches per the roadmap move into Phase 3, trust and
accountability, starting with audit logging, which is also where this
branch's webhook delivery attempts, successes, and failures become worth
recording as their own auditable events.
