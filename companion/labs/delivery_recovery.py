"""Trace one pending send and consumer crash recovery with synthetic state."""

from collections import deque
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Envelope:
    event_id: str
    trade_key: tuple[str, str, int]
    price: str


class UnresolvedPublish(RuntimeError):
    """The send budget expired without a confirmed acknowledgement."""


def publish_pending(envelope, publish, wait, *, max_attempts=3):
    if max_attempts < 1:
        raise ValueError("max_attempts must be positive")

    delay = 1
    for attempt in range(1, max_attempts + 1):
        try:
            return publish(envelope)
        except (TimeoutError, ConnectionError) as exc:
            if attempt == max_attempts:
                raise UnresolvedPublish(
                    f"{envelope.event_id}: no ACK after {max_attempts} attempts"
                ) from exc
            wait(delay)
            delay = min(2 * delay, 8)


@dataclass
class FakeBroker:
    outcomes: deque[str]
    attempted: list[Envelope] = field(default_factory=list)
    deliveries: list[Envelope] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)

    def publish(self, envelope: Envelope) -> int:
        self.attempted.append(envelope)
        outcome = self.outcomes.popleft()
        if outcome == "fail before append":
            self.trace.append("timeout before append")
            raise TimeoutError("send timed out")

        offset = len(self.deliveries)
        self.deliveries.append(envelope)
        self.trace.append(f"append offset {offset}")
        if outcome == "lose ACK":
            self.trace.append("ACK lost")
            raise TimeoutError("send timed out")

        assert outcome == "acknowledge", outcome
        self.trace.append("ACK received")
        return offset


class ConsumerCrash(RuntimeError):
    """A synthetic process failure between two modeled durable steps."""


@dataclass
class DurableLanding:
    files: dict[int, Envelope] = field(default_factory=dict)
    manifest: set[int] = field(default_factory=set)
    next_offset: int = 0

    def land(self, envelope: Envelope, *, crash_after: str | None = None) -> list[str]:
        offset = self.next_offset
        trace = []
        if offset in self.files:
            if self.files[offset] != envelope:
                raise ValueError(f"conflicting payload for offset {offset}")
            trace.append("reuse file")
        else:
            self.files[offset] = envelope
            trace.append("publish file")
        if crash_after == "file":
            raise ConsumerCrash("after file")

        if offset in self.manifest:
            trace.append("verify manifest")
        else:
            self.manifest.add(offset)
            trace.append("write manifest")
        if crash_after == "manifest":
            raise ConsumerCrash("after manifest")

        self.next_offset += 1
        trace.append("commit offset")
        return trace


def trace_send(
    name: str, envelope: Envelope, outcomes: list[str], expected_deliveries: int
) -> None:
    broker = FakeBroker(deque(outcomes))
    waits = []
    try:
        publish_pending(envelope, broker.publish, waits.append)
    except UnresolvedPublish as exc:
        result = str(exc)
    else:
        result = "confirmed"

    exhausted = all(outcome == "fail before append" for outcome in outcomes)
    assert (result != "confirmed") == exhausted
    assert len(broker.attempted) == len(outcomes)
    assert all(attempt is envelope for attempt in broker.attempted)
    assert waits == [1, 2][: len(outcomes) - 1]

    landing = DurableLanding()
    for delivery in broker.deliveries:
        landing.land(delivery)
    keys = {entry.trade_key for entry in landing.files.values()}
    assert len(landing.files) == landing.next_offset == expected_deliveries
    assert len(keys) == min(expected_deliveries, 1)

    print(f"{name}: {' -> '.join(broker.trace)}")
    print(
        f"  same envelope={envelope.event_id}, sends={len(broker.attempted)}, "
        f"raw attempts={len(landing.files)}, curated keys={len(keys)}, "
        f"waits={waits}, result={result}"
    )


def trace_consumer_restart(envelope: Envelope, boundary: str) -> None:
    landing = DurableLanding()
    try:
        landing.land(envelope, crash_after=boundary)
    except ConsumerCrash as exc:
        assert landing.next_offset == 0
        assert len(landing.files) == 1
        assert len(landing.manifest) == int(boundary == "manifest")
        print(
            f"crash {exc}: files={len(landing.files)}, "
            f"manifest={len(landing.manifest)}, next offset={landing.next_offset}"
        )
    else:
        raise AssertionError("expected a consumer crash")

    trace = landing.land(envelope)
    assert landing.files == {0: envelope}
    assert landing.manifest == {0}
    assert landing.next_offset == 1
    print(f"  restart: {' -> '.join(trace)}, files=1, manifest=1, next offset=1")


def main() -> None:
    envelope = Envelope("sim:BTCUSDT:42", ("sim", "BTCUSDT", 42), "62000.10")
    trace_send("pre-append failure", envelope, ["fail before append", "acknowledge"], 1)
    trace_send("lost ACK", envelope, ["lose ACK", "acknowledge"], 2)
    trace_send("exhaustion", envelope, ["fail before append"] * 3, 0)
    trace_consumer_restart(envelope, "file")
    trace_consumer_restart(envelope, "manifest")


if __name__ == "__main__":
    main()
