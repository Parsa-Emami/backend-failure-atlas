# A commit boundary is not a delivery guarantee

A database does not atomically commit another service's side effects. If a worker saves business state and then publishes an event, it can stop between those steps. Publishing first has the inverse failure: consumers may act on a state that never commits.

[Transactional outbox (BFA‑008)](../../cases/bfa-008-transactional-outbox/case.yaml) demonstrates the local remedy. Save the domain change and outbox record in one local transaction, then publish asynchronously. An interrupted publisher can still send a duplicate. Plan the consumer's deduplication separately; do not claim end-to-end exactly-once delivery from an outbox alone.

| Boundary | Regression question | What it does not prove |
| --- | --- | --- |
| Local transaction | Does commit include durable intent to publish? | A subscriber received the event. |
| Publisher acknowledgement | Can a retried publication be tolerated? | The consumer completed its business action. |
| Consumer commit | Are duplicate deliveries harmless under the same key? | There will be no reordering, gaps or retries. |
| Compensation | When a later step fails, did the earlier resource reach the expected business state? | That time was rolled back or no prior effect was visible. |

Keep failure windows explicit: interrupt between commit and publication, between consumer persistence and acknowledgement, and during compensation. Start with synthetic fixtures, bounded inputs and one measured observable per invariant. Independent review and real deployment acceptance remain separate.
