# Build Log: outbox_pattern

## What this branch built

This branch added the transactional outbox pattern to ChargeCore_LedgerAPI,
closing a real gap between a charge or refund succeeding and any outside
system, such as a merchant's webhook endpoint, actually finding out about it.

Specifically, this branch includes:

* An `OutboxEvent` model and `outbox_events` table, holding an event type, a
  stored payload snapshot, a delivery status, an attempt count, and the
  timestamp of the last delivery attempt.
* A write into `create_refund` that adds an outbox event to the same
  database session as the refund itself, so both are staged together and
  either commit together or neither does.
* A delivery function, `process_pending_events`, that selects pending
  events using row level locking with skip locked, attempts delivery
  through an injectable delivery function, and updates status and attempt
  counts based on the outcome.
* A retry ceiling, `MAX_ATTEMPTS`, after which a repeatedly failing event
  is marked failed instead of remaining pending forever.
* A full test suite covering successful delivery, a failed delivery that
  correctly stays pending below the retry ceiling, and a failed delivery
  that correctly flips to failed exactly at the ceiling, not before.

## Key decisions and the reasoning behind them

**The outbox event is written in the same transaction as the thing it
describes, not sent directly.** If a charge or refund succeeds and the
process then crashes before a webhook is sent, retry logic on the webhook
call itself cannot help, since nothing was ever attempted in the first
place. Writing a durable record of intent to notify, in the same
transaction as the event it describes, guarantees the two either both
exist or neither does, removing the crash window entirely.

**The payload is a stored snapshot, not a live reference to the charge or
refund.** By the time an event is actually delivered, the underlying
charge or refund may have changed state. Storing the relevant fields
directly in the event at creation time means delivery always reflects what
was true at the moment the event happened, not whatever happens to be true
later.

**Delivery runs as a separate, independent process from whatever handles
the original request.** Tying delivery to the same process and lifecycle
as request handling means any in memory delivery state is lost the moment
that process crashes or restarts, and couples two concerns, request
latency and delivery reliability, that have no reason to be coupled. Since
the outbox table itself is the shared state between the two, they can
crash, restart, or scale independently without losing anything.

**Row level locking with skip locked, not a simple select, protects
against multiple delivery workers running at once.** Two workers querying
for pending events at the same moment could otherwise both claim and
attempt to deliver the same event. A plain lock without skip locked would
also work correctly, but would make a second worker wait behind the first
rather than moving on to a different available row, which defeats the
purpose of running more than one worker. Skip locked lets each worker
claim a different row and proceed in parallel.

**A failed delivery leaves the event pending until the retry ceiling is
reached, rather than using a separate retry loop.** This keeps the retry
mechanism simple: the next run of the delivery process naturally picks up
anything still pending, no separate scheduling logic is needed until the
ceiling is hit, at which point the event is marked failed and stops being
retried automatically.

**The delivery function is injectable, defaulting to a mock.** The actual
mechanism for testing the outbox pattern, the transactional write, the
locking behavior, and the retry ceiling, does not depend on whether
delivery is a real HTTP call or a mock. Making the delivery function a
parameter let the concurrency and retry logic be tested directly and
deterministically, without needing a real or fake HTTP server in place
yet.

## Honest limitations

* Delivery is fully mocked. `mock_deliver` always succeeds unless a test
  explicitly overrides it. There is no real HTTP call to a merchant
  endpoint yet.
* No HMAC signing exists yet, so a merchant receiving a real webhook would
  currently have no way to verify it actually came from this system.
* No outbound timeout exists yet, since there is no real outbound call to
  time out.
* At least once delivery semantics are not yet documented as a contract
  anywhere a merchant integrating against this API would see it, since
  there is no real delivery or documentation surface yet.
* `create_refund` still uses a placeholder idempotency key, unrelated to
  this branch but still present, since the idempotency branch has not been
  built yet.

## Test strategy

Tests reuse the same test database and transaction rollback isolation
established in the data model branch. A plain helper function, rather than
a pytest fixture, creates outbox event rows for these tests, since nothing
here requires pytest to resolve a chain of dependent fixtures, every test
already receives the database session directly.

Three behaviors are covered directly: a pending event is correctly marked
delivered and its attempt count and last attempted timestamp are updated,
a failed delivery below the retry ceiling leaves the event pending for a
future retry, and a failed delivery exactly at the retry ceiling is marked
failed rather than left pending indefinitely.

## Status

This branch is complete and ready to open as a pull request against main.
Real webhook delivery, including HTTP calls, HMAC signing, and timeout
handling, is deliberately deferred to the next branch,
background_jobs_and_webhooks, rather than folded into this one, since the
two are genuinely different concerns, a database and concurrency problem
here, and a network and security problem there.
