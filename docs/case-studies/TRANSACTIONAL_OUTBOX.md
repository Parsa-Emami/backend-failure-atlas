# Designing a transactional outbox that survives a missed send

**Engineering case study · Backend Failure Atlas · BFA-008**

A database commit is not a publish acknowledgement. Here both producers commit one order and stop before sending. A replacement relay runs twice. The broken design leaves **one durable order and zero observed events**; with a transactional outbox the receiver sees **one event for that order**. This is an offline SQLite experiment, not evidence of production or broker delivery guarantees.

[View the no-install lab](https://parsa-emami.github.io/backend-failure-atlas/cases/bfa-008-transactional-outbox/index.html) · [Case contract](../../cases/bfa-008-transactional-outbox/case.yaml) · [Reproduce locally](#reproduce-locally)

## Context, options and decision

Suppose downstream work should start when an order is created. Saving the order and notifying a different system are independent operations. If the worker stops between the two, a replacement worker may not know what to publish. The experiment needed a deterministic failure window without a broker, network, credentials or actual process termination.

| Option | Trade-off |
| --- | --- |
| Commit, then send from the request | Simple happy path; a retry owned only by the stopped process cannot recover the missing intent. |
| Send before committing | Trades the missing event for another failure mode: announcing an order that later rolls back. |
| Commit the order and a durable outbox row together | Keeps the critical write atomic in one database; adds a relay, lag, retries and retention to operate. |
| Derive events from change data capture (CDC) | Can eliminate application polling; still needs event contracts, offsets, replay and infrastructure outside this lab. |

**Chosen design:** commit the order and its pending event in one transaction, then decouple publishing. The temporary on-disk database is closed and reopened; the relay gets only persisted state. It sends to an in-process receiver, then commits the delivered marker. The second pass skips marked rows. The broken variant has the same table but never writes the intent.

```text
Broken: BEGIN → order → COMMIT → stop before send
                                ↳ reopen → no intent → no event
Fixed:  BEGIN → order + intent → COMMIT → stop before send
                                         ↳ reopen → send → mark delivered
                                         ↳ second pass skips the marked row
```

## Evidence: a zero backlog can hide missing work

The [fixture implementation](https://github.com/Parsa-Emami/backend-failure-atlas/blob/489692f0a59bf1008eac1d3c3987f9375cf760d6/src/backend_failure_atlas/reliability.py#L61-L89) returns facts; the [same invariant predicate](https://github.com/Parsa-Emami/backend-failure-atlas/blob/489692f0a59bf1008eac1d3c3987f9375cf760d6/src/backend_failure_atlas/labs.py#L179-L182) evaluates both variants. It requires one durable order, one event observed by the synthetic receiver, zero pending rows and two recovery passes.

| Observable after recovery | Broken | Fixed |
| --- | ---: | ---: |
| `orders_committed` | 1 | 1 |
| `delivered_events` | 0 | 1 |
| `pending_events` | 0 | 0 |
| `recovery_passes` | 2 | 2 |
| Outcome / CLI exit | `invariant_violation` / 10 | `invariant_holds` / 0 |

[Broken JSON](https://parsa-emami.github.io/backend-failure-atlas/cases/bfa-008-transactional-outbox/broken.json) · [Fixed JSON](https://parsa-emami.github.io/backend-failure-atlas/cases/bfa-008-transactional-outbox/fixed.json)

The broken path also shows zero pending rows: there was nothing to retry. A backlog alert by itself misses the loss. Reconcile durable source state and observed effects, and track the age of pending events as a separate measure.

## Reproduce locally

After the [locked setup](../../README.md#verify-the-first-failure), run these commands separately:

```sh
uv run --locked bfa run BFA-008 broken --evidence outbox-broken.json
uv run --locked bfa run BFA-008 fixed --evidence outbox-fixed.json
```

Inspect `observed` in each JSON record, and check the exit immediately (`$?` in Bash/zsh; `$LASTEXITCODE` in PowerShell). Do not join commands with `&&`; exit 10 is expected for the broken case. The browser only shows pre-generated evidence.

## Security, performance and the next experiment

- **Send before marker commit:** a relay that stops after publishing could resend on restart. Downstream consumers need a stable event ID and deduplication in the transaction that commits their effect. [BFA-007](../../cases/bfa-007-duplicate-message-delivery/case.yaml) illustrates this separately; the two fixtures are not a combined broker test.
- **Operations and security:** a deployment should minimize payload data, give the relay only the required database and broker permissions, and define retention and retry limits. The lab does not test these controls.
- **Performance and ordering:** this is one order with one sequential relay. No throughput, latency, acknowledgement, concurrent claims, ordering, or exactly-once delivery claims follow from it.
- **Next evidence:** in a disposable real broker/database environment, interrupt the relay after broker acknowledgement but before marking delivery. Verify that send attempts may repeat while the consumer commits one local effect. Then measure lag and recovery under bounded load, with observable per-order reconciliation.

Further reading: [Atlas distributed transactions field guide](../guides/DISTRIBUTED_TRANSACTIONS.md) and [AWS Prescriptive Guidance: Transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).
