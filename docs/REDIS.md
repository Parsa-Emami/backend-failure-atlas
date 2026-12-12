# Optional real Redis companions

The portable cases are simulations. The optional proofs below use installed Redis server and CLI binaries (Redis 7+, Linux/Unix with a writable `/tmp`). The command launches a new disposable Redis process with **TCP disabled**, no persistence, and a private Unix socket. No external connection or credentials are accepted. It stops Redis and clears the temporary directory after each run.

```sh
uv sync --locked
uv run --locked bfa redis-verify --redis-bin "$(dirname "$(command -v redis-server)")"
uv run --locked bfa redis-verify BFA-012 --redis-bin "$(dirname "$(command -v redis-server)")"
```

- **BFA-012:** Stop after the first SET command. Redis `PTTL` reports a persistent key for the broken write and a registered TTL when the write includes `PX`. This proof validates the expiration metadata, not delivery timing or elapsed-time behavior.
- **BFA-013:** End A explicitly, acquire as B, apply A's delayed release, then try C. The broken DEL removes B's lease; the guarded compare-and-delete leaves it intact. This proves one single-process command boundary only, not distributed fencing, failover, clock accuracy, or replay safety.

Missing binaries or communication errors are infrastructure failures (exit 20). An unexpected outcome is not an intended failure and must not be promoted to evidence. This does not turn the message-broker simulations into broker proof.
