# Count effects, not successes

An idempotency key identifies a logical operation, not a single HTTP attempt. When a response is lost after a commit, the next request is usually a retry of that same operation. A response count cannot tell you whether the business effect was executed twice.

Start with [BFA‑001](../../cases/bfa-001-duplicate-payment/case.yaml). The paired fixture holds request identity constant and counts the ledger entries for that key: **3 broken, 1 fixed**. Separate requests that use a different scope or payload are not evidence of the same logical operation.

## Transfer the invariant to your own backend

1. Define scope before choosing storage: tenant, operation type, and caller-provided key. Define behavior on payload mismatch instead of reusing an unrelated result or failing open.
2. Make deduplication and the local business effect atomic where possible. A preliminary existence check outside the committing transaction does not reserve the operation.
3. Retry after the commit and before the response is observed. Check the number of durable effects and what the retry returns, not just HTTP status.
4. If another system owns the effect, identify its contract. A local idempotency row does not prove an external provider ran only once. Track retry keys and reconcile final outcomes.

[Duplicate delivery (BFA‑007)](../../cases/bfa-007-duplicate-message-delivery/case.yaml) applies the same idea to a retried message. [Distributed boundaries](DISTRIBUTED_TRANSACTIONS.md) explains what a broker acknowledgement and an outbox do not guarantee.
