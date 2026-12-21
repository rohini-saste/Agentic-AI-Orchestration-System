"""Tests for the async pub/sub message bus."""

import pytest

from app.message_bus import InProcessAsyncBus
from app.schemas import MessageEnvelope


@pytest.mark.asyncio
async def test_bus_pubsub_and_wildcard() -> None:
    bus = InProcessAsyncBus()
    received_exact: list[str] = []
    received_wild: list[str] = []

    async def h_exact(env: MessageEnvelope) -> None:
        received_exact.append(env.topic)

    async def h_wild(env: MessageEnvelope) -> None:
        received_wild.append(env.topic)

    bus.subscribe("anomaly.detected", h_exact)
    bus.subscribe("anomaly.*", h_wild)

    env = MessageEnvelope(
        sender="TestSender",
        topic="anomaly.detected",
        type="AnomalyEvent",
        payload={"machine_id": "CNC_01"},
    )
    await bus.publish_and_deliver_sync(env)

    assert received_exact == ["anomaly.detected"]
    assert received_wild == ["anomaly.detected"]
    assert len(bus.get_recent_messages()) == 1
