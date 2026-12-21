"""Async topic-based pub/sub message bus behind an abstract interface.

Designed so the in-process asyncio implementation can be swapped for
NATS, Kafka, or Redis Streams in production without changing agent code.
"""

from __future__ import annotations

import asyncio
import fnmatch
import logging
from abc import ABC, abstractmethod
from collections import deque
from typing import Awaitable, Callable

from app.schemas import MessageEnvelope

logger = logging.getLogger("factorymind.bus")

MessageHandler = Callable[[MessageEnvelope], Awaitable[None]]


class AbstractMessageBus(ABC):
    """Abstract pub/sub message bus interface (swappable for NATS/Kafka)."""

    @abstractmethod
    async def publish(self, envelope: MessageEnvelope) -> None:
        """Publish a typed message envelope to its topic."""

    @abstractmethod
    def subscribe(self, topic_pattern: str, handler: MessageHandler) -> None:
        """Register an async handler for a topic or wildcard pattern."""

    @abstractmethod
    async def start(self) -> None:
        """Start any background dispatch loops."""

    @abstractmethod
    async def stop(self) -> None:
        """Gracefully drain and stop the bus."""


class InProcessAsyncBus(AbstractMessageBus):
    """In-process asyncio pub/sub bus with wildcard matching and trace history."""

    def __init__(self, max_history: int = 250) -> None:
        self._subscribers: list[tuple[str, MessageHandler]] = []
        self._queue: asyncio.Queue[MessageEnvelope] = asyncio.Queue()
        self._history: deque[MessageEnvelope] = deque(maxlen=max_history)
        self._running: bool = False
        self._worker_task: asyncio.Task[None] | None = None
        self._observer_callbacks: list[MessageHandler] = []

    def subscribe(self, topic_pattern: str, handler: MessageHandler) -> None:
        """Subscribe a handler to a topic (supports '*' / '?' fnmatch wildcards)."""
        self._subscribers.append((topic_pattern, handler))
        logger.debug("Subscribed handler %s to topic '%s'", handler.__qualname__, topic_pattern)

    def add_observer(self, handler: MessageHandler) -> None:
        """Attach a read-only observer (e.g., WebSocket broadcaster)."""
        self._observer_callbacks.append(handler)

    async def start(self) -> None:
        """Start the background message dispatch loop."""
        if self._running:
            return
        self._running = True
        self._worker_task = asyncio.create_task(self._dispatch_loop(), name="message-bus-loop")
        logger.info("InProcessAsyncBus started")

    async def stop(self) -> None:
        """Stop the dispatch loop."""
        self._running = False
        if self._worker_task is not None:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
            self._worker_task = None
        logger.info("InProcessAsyncBus stopped")

    async def publish(self, envelope: MessageEnvelope) -> None:
        """Enqueue an envelope for async delivery."""
        self._history.append(envelope)
        await self._queue.put(envelope)

    async def publish_and_deliver_sync(self, envelope: MessageEnvelope) -> None:
        """Publish and immediately await all matching handlers (useful for deterministic tests)."""
        self._history.append(envelope)
        await self._deliver(envelope)

    def get_recent_messages(self, limit: int = 50) -> list[dict]:
        """Return recent message envelopes for the trace viewer."""
        items = list(self._history)[-limit:]
        return [m.model_dump(mode="json") for m in items]

    async def _dispatch_loop(self) -> None:
        while self._running:
            try:
                envelope = await self._queue.get()
                await self._deliver(envelope)
                self._queue.task_done()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("Error in message bus dispatch loop: %s", exc)

    async def _deliver(self, envelope: MessageEnvelope) -> None:
        for observer in self._observer_callbacks:
            try:
                await observer(envelope)
            except Exception as exc:
                logger.warning("Bus observer error: %s", exc)

        tasks: list[Awaitable[None]] = []
        for pattern, handler in self._subscribers:
            if fnmatch.fnmatch(envelope.topic, pattern):
                tasks.append(self._safe_invoke(handler, envelope))

        if tasks:
            await asyncio.gather(*tasks)

    @staticmethod
    async def _safe_invoke(handler: MessageHandler, envelope: MessageEnvelope) -> None:
        try:
            await handler(envelope)
        except Exception as exc:
            logger.exception(
                "Subscriber %s failed on topic %s (corr=%s): %s",
                handler.__qualname__,
                envelope.topic,
                envelope.correlation_id,
                exc,
            )
