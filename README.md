# ChargeCore_LedgerAPI

A Stripe like payments and billing API: merchants create charges, issue
refunds, and receive webhooks. Built with the production concerns a real
payments system needs from the start, not bolted on afterward: authentication
and authorization, idempotency, background jobs, an outbox pattern for
reliable events, audit logging, observability, rate limiting, and API
versioning.

Each production concern gets its own design pass, its own implementation, its
own tests, and its own build log documenting the reasoning and honest
limitations, before it merges into main.

## Status

In progress. Two branches complete and merged so far.

### Completed

**Core data model.** Charges and refunds, modeled with an explicit, enforced
state machine rather than a loose status field. Money is stored as integer
cents, never as a float. Refunds live in their own table, each with its own
identity, so a charge can be partially refunded more than once with a full
history. Details in `docs/build_log_core_data_model.md`.

**Auth.** Merchant identity and API key based authentication, matching the
shape of Stripe's own keys. Permissions live on the key itself rather than
the merchant, since one merchant can hold multiple keys with different
allowed actions. Keys are hashed before storage and shown in plaintext
exactly once, at creation. Details in `docs/build_log_auth.md`.

### Not yet built

* An API layer. Everything so far has been tested directly against the
  models and service functions, not through real HTTP endpoints.
* The transactional outbox pattern, and reliable webhook delivery.
* Audit logging, kept as a distinct concept from observability logging.
* Observability: structured logs, health checks, and metrics.
* Rate limiting and caching.
* API versioning, pagination, and documentation.
* Containerization for production, and CI/CD.

## Stack

Python and FastAPI, PostgreSQL, SQLAlchemy, Alembic for migrations, and
pytest for testing. Postgres was chosen specifically for guarantees this
project relies on: real unique constraints under concurrent writes, row
level locking, and true transactional isolation, none of which SQLite
provides reliably enough to trust the concurrency work this project is
built around.

## Local development

A `docker compose.yml` file runs Postgres locally with a persistent
volume. Database configuration is read from environment variables, never
hardcoded, see `.env.example` for what is required.

