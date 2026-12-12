"""Opt-in real Redis checks over a temporary, private Unix socket.

Only binaries and a synthetic fixture are accepted. TCP and persistence stay
disabled; no existing Redis connection or user namespace is accessible.
"""
from __future__ import annotations

from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic, sleep


class RedisProtocolError(RuntimeError):
    pass


@contextmanager
def server(redis_bin: Path):
    daemon, cli = (redis_bin.resolve() / name for name in ("redis-server", "redis-cli"))
    for binary in (daemon, cli):
        if not binary.is_file():
            raise FileNotFoundError(binary)
    with TemporaryDirectory(prefix="bfa-redis-", dir="/tmp") as temp:
        directory = Path(temp)
        sock = directory / "redis.sock"
        child = subprocess.Popen(
            [str(daemon), "--port", "0", "--unixsocket", str(sock), "--unixsocketperm", "700",
             "--daemonize", "no", "--save", "", "--appendonly", "no", "--dir", str(directory)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        # A caller's ambient Redis credential cannot affect the disposable fixture.
        env = {k: v for k, v in os.environ.items() if k != "REDISCLI_AUTH"}

        def call(*args: str) -> str:
            result = subprocess.run(
                [str(cli), "-s", str(sock), "--raw", "-e", *args],
                env=env, check=True, capture_output=True, text=True, timeout=5,
            )
            return result.stdout.rstrip("\n")

        try:
            deadline = monotonic() + 8
            while True:
                if child.poll() is not None:
                    raise OSError("Private Redis fixture exited before readiness")
                if sock.is_socket():
                    try:
                        # A socket can exist before Redis accepts commands.
                        if call("PING") == "PONG":
                            break
                    except subprocess.CalledProcessError:
                        pass
                if monotonic() >= deadline:
                    raise TimeoutError("Private Redis fixture failed its startup deadline")
                sleep(0.025)
            yield call
        finally:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait(timeout=5)


def _expect(actual: str, expected: str) -> None:
    if actual != expected:
        raise RedisProtocolError(f"Unexpected Redis response; expected {expected!r}")


def ttl_gap(fixed: bool, call) -> dict:
    key = "bfa:temporary"
    call("DEL", key)
    command = ("SET", key, "synthetic", "PX", "120000") if fixed else ("SET", key, "synthetic")
    _expect(call(*command), "OK")
    # Stop the writer at that first command. Check the real expiration
    # metadata right away instead of relying on sleep and wall-clock expiry.
    ttl = int(call("PTTL", key))
    if ttl == -2:
        raise RedisProtocolError("Fixture key disappeared before the TTL observation")
    return {"temporary_value_present": call("GET", key) == "synthetic",
            "expiration_registered": ttl > 0, "persistent": ttl == -1}


def ttl_holds(o: dict) -> bool:
    return o["temporary_value_present"] and o["expiration_registered"] and not o["persistent"]


def lease_ownership(fixed: bool, call) -> dict:
    key = "bfa:lease"
    call("DEL", key)
    _expect(call("SET", key, "a", "NX", "PX", "120000"), "OK")
    # PEXPIRE 0 deterministically ends A before B acquires. This is a
    # scheduler step, not a test of the server's expiry timer accuracy.
    _expect(call("PEXPIRE", key, "0"), "1")
    _expect(call("SET", key, "b", "NX", "PX", "120000"), "OK")
    if fixed:
        call("EVAL", "if redis.call('GET', KEYS[1]) == ARGV[1] then "
             "return redis.call('DEL', KEYS[1]) end; return 0", "1", key, "a")
    else:
        call("DEL", key)
    preserved = call("GET", key) == "b"
    response = call("SET", key, "c", "NX", "PX", "120000")
    if response not in ("", "OK"):
        raise RedisProtocolError("Unexpected contender acquisition response")
    return {"second_holder_preserved": preserved, "third_acquired": response == "OK"}


def lease_holds(o: dict) -> bool:
    return o["second_holder_preserved"] and not o["third_acquired"]


REDIS_CASES = {
    "BFA-012": (ttl_gap, ttl_holds, {
        "temporary_value_present": True, "expiration_registered": False, "persistent": True,
    }),
    "BFA-013": (lease_ownership, lease_holds, {
        "second_holder_preserved": False, "third_acquired": True,
    }),
}


def verify(redis_bin: Path, case_ids: tuple[str, ...]) -> list[dict]:
    records = []
    with server(redis_bin) as call:
        for case_id in case_ids:
            workload, invariant, expected_broken = REDIS_CASES[case_id]
            for variant in ("broken", "fixed"):
                observed = workload(variant == "fixed", call)
                outcome = "invariant_holds" if invariant(observed) else "invariant_violation"
                diagnostic = None
                if variant == "broken" and (outcome != "invariant_violation" or observed != expected_broken):
                    outcome, diagnostic = "test_failure", "UnexpectedBrokenObservation"
                records.append({"schema_version": 1, "case_id": case_id, "engine": "redis",
                                "variant": variant, "outcome": outcome, "observed": observed,
                                "diagnostic": diagnostic})
    return records
