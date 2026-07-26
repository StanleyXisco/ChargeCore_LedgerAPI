# Build Log: core_data_model

## What this branch built

This branch stood up the foundational data model for ChargeCore_LedgerAPI: two
tables, `charges` and `refunds`, along with the logic that enforces how a charge
is allowed to move through its lifecycle and how refunds are validated against
it.

Specifically, this branch includes:

* The `Charge` and `Refund` SQLAlchemy models, with all fields designed before
  any code was written.
* An explicit charge state machine: `pending`, `succeeded`, `failed`,
  `refunded`, and `partially_refunded`, with a transition table that defines
  exactly which moves between those states are legal.
* A `transition_to` method on the `Charge` model that enforces the transition
  table at the point where a charge actually changes state, so the rule holds
  no matter what code calls it.
* A `create_refund` service function that sums prior successful refunds
  against a charge, rejects a refund that would exceed the original charge
  amount, and decides whether the resulting state is `refunded` or
  `partially_refunded` based on whether the total refunded now equals the
  original amount.
* A full Alembic migration setup, wired to read the database connection from
  an environment variable rather than a hardcoded value.
* A test suite covering the state machine and the refund service, run against
  a dedicated test database with transaction rollback isolation, so tests
  never touch real development data.

## Key decisions and the reasoning behind them

**Postgres over SQLite.** Later phases of this project depend on real
concurrency guarantees, such as a unique constraint holding under simultaneous
writes for idempotency keys, and row level locking for refund safety. SQLite's
concurrency model is too weak to reliably exercise the exact race conditions
this project is meant to teach, so Postgres was chosen from the start.

**Integer cents over Decimal.** Both approaches avoid the precision problems
of floating point numbers, but Decimal only stays safe if a set of strict
rules are followed everywhere, forever: never constructing a Decimal from a
float, never letting a float literal touch an amount, and handling
serialization at the API boundary carefully. Integer cents remove the failure
mode entirely, since a plain integer cannot carry floating point imprecision.
This is also the same convention Stripe's own API uses.

**Refunds as their own table, not a column on charges.** A single running
total on the charge could not represent the history of multiple partial
refunds, could not give each refund its own idempotency key, and could not
give the audit log a distinct resource to point to for each refund action.
A separate `refunds` table, linked by foreign key, was required by those
constraints, not just chosen for tidiness.

**The transition table lives outside the enum, and the enforcement method
lives on the Charge model, not on the enum.** The enum's only job is to
define which values are valid. The transition table describes a relationship
between values, and enforcement requires an actual row with real data such as
an id and a current status, which only a Charge instance has. Keeping these
three responsibilities separate keeps each one easy to find and easy to
reason about on its own.

**A separate why log, alongside this build log.** The build log describes
what was built. A shorter, personal log kept separately records why each
decision was made, in my own words, so the reasoning is something I actually
internalized rather than something I only read.

## Honest limitations

* `merchant_id` on the `Charge` model is a plain UUID with no foreign key
  constraint yet, since the `merchants` table does not exist. This is marked
  with a TODO comment directly in the code and will be resolved in the auth
  branch.
* `create_refund` does not yet handle idempotency keys. The `Refund` model has
  the fields for it, but the service function does not populate them. This
  will be completed when the idempotency branch is built.
* `create_refund` does not commit the database transaction itself. This is
  intentional. The calling code controls the transaction boundary, which will
  matter once audit log entries need to be written in the same transaction as
  a refund.
* No API layer exists yet. Everything so far has been tested directly against
  the models and service functions, not through HTTP endpoints.
* No real card data handling exists, and none is planned. The system is
  designed to only ever receive an opaque payment token, mirroring how real
  payment processors keep tokenization outside the scope of a merchant's own
  backend.

## Test strategy

Tests run against a dedicated `payments_test` database on the same Postgres
container as development, never against the real development database. Each
test runs inside an outer transaction opened directly on the database
connection, and that transaction is rolled back after the test finishes. This
means even a commit performed by code under test only closes a nested
savepoint, not the real transaction, so no test can leave data behind for the
next one.

Three behaviors are covered directly:

1. A legal charge transition succeeds.
2. An illegal charge transition raises an error and leaves the charge
   unchanged.
3. Refund creation correctly distinguishes a full refund from a partial one,
   and rejects a refund that would exceed the original charge amount without
   leaving any side effect on the charge's state.

## Status

This branch is complete and ready to merge into main. The next branch per the
roadmap is auth, which is also where merchant_id will receive its real
foreign key.
