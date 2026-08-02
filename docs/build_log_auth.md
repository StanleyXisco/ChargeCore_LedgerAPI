# Build Log: auth

## What this branch built

This branch added merchant identity and API key based authentication and
authorization to ChargeCore_LedgerAPI.

Specifically, this branch includes:

* A `Merchant` model, a simple table holding one row per merchant.
* An `ApiKey` model, with its own identity, a hashed secret, a short
  recognizable prefix, a list of permitted actions, and a nullable revoked
  timestamp.
* A real foreign key from `Charge.merchant_id` to `merchants.id`, replacing
  the stubbed UUID column left in place since the data model branch.
* Key generation logic that produces a random plaintext secret, hashes it
  before storage, and returns the plaintext exactly once so it can be shown
  to a merchant and never stored again.
* Authentication logic that looks up a key by its hash and rejects both
  unknown keys and revoked keys with the same generic error, so neither
  case leaks information to a caller about which one occurred.
* Authorization logic that checks whether an authenticated key's permission
  list includes a specific requested action.
* A combined helper that performs both checks in sequence, built entirely
  out of the two smaller functions, for the common case every future
  protected endpoint will need.
* A full test suite covering successful authentication, unknown keys,
  revoked keys, permitted actions, denied actions, and the combined helper,
  including a test that specifically confirms a valid but under permissioned
  key still fails with the correct, distinct error.

## Key decisions and the reasoning behind them

**Permissions live on the API key, not on the merchant.** A merchant can
reasonably hold more than one key, each meant for a different purpose with
a different set of allowed actions, a charge creation service should not
necessarily hold the same privileges as a finance dashboard. This is the
same shape of reasoning that put refunds in their own table instead of a
column on charges, one parent, potentially many children, each with its own
identity and its own data.

**Revoking a key sets a timestamp rather than deleting the row.** Deleting
a key would destroy the historical record of which key created which
charges, and any audit log entry referencing that key would point at
nothing. Marking a key revoked instead keeps it as a real, permanent
record, no longer usable, but still resolvable by anything that references
it. This is the same principle already applied to why the audit log design
must be append only.

**A fast hash, not a slow one, for the key secret.** Slow, deliberately
expensive hashing algorithms such as bcrypt exist to defend against
guessing attacks on values a human chose, since human chosen passwords
come from a small, guessable space. An API key is generated randomly by
the system itself, not chosen by a person, so there is no meaningful
guessing attack to defend against. A fast hash such as SHA two fifty six
gives the same protection against a stolen database while remaining
practical to check on every single incoming request, which a slow hash
would not be at real traffic volume.

**Unknown keys and revoked keys raise the same error.** Returning a
different error for each case would let an attacker learn whether a given
key string was ever valid in the first place, simply by observing which
error came back. Treating both as one generic authentication failure
removes that information leak entirely.

**Authentication and authorization stay as two separate functions, with a
third one composing them.** Some situations only need to confirm a key is
real and active, without checking a specific permission. Collapsing both
checks into a single function would remove that flexibility. The combined
helper does not replace the two smaller functions, it exists because the
sequence of authenticate then check permission repeats at nearly every
protected endpoint, which is a real, concrete pattern worth naming once
rather than one invented for its own sake.

## Honest limitations

* No API layer exists yet. Every piece of this branch has been tested
  directly against the service functions, not through an actual HTTP
  request or an Authorization header. Wiring this into real endpoints is
  future work once the API layer itself is built.
* Key creation, rotation, and revocation have no endpoints. The key
  generation function exists and is tested, but nothing outside of tests
  calls it yet. A merchant cannot currently request a new key or revoke an
  existing one through this system.
* Permission editing has no access control of its own yet. The data model
  can store a list of permissions on a key, but who is allowed to change
  that list once a key exists is a rule this branch deliberately did not
  build, since the actions being permissioned did not yet exist as real
  endpoints to guard.

## Test strategy

Tests reuse the same test database and transaction rollback isolation
established in the data model branch. Two new factory fixtures were added,
one for creating a merchant with sensible defaults, and one for creating an
API key tied to a merchant, which returns both the stored row and the
plaintext secret, since tests need the plaintext to simulate an incoming
request the same way a real caller would send it, while the plaintext
itself is never stored anywhere in the system.

Seven behaviors are covered directly: a valid key authenticating
successfully, an unknown key failing, a revoked key failing with the same
error as an unknown key, a key with the correct permission passing, a key
without the correct permission failing, the combined helper succeeding when
both checks would pass individually, and the combined helper specifically
failing with the permission error rather than the authentication error when
a key is valid but under permissioned.

## Status

This branch is complete and ready to open as a pull request against main.
The next branch per the roadmap moves into reliable side effects, starting
with the transactional outbox pattern, which is also where this
authentication logic will begin to matter for real, once endpoints exist
for it to protect.
