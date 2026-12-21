"""Base class for all autonomous FactoryMind agents."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from typing import Any

from app.memory import IncidentMemory
from app.message_bus import AbstractMessageBus
from app.schemas import AgentMetricSnapshot, MessageEnvelope
from app.tools import ToolRegistry


class BaseAgent(ABC):
    """Shared lifecycle, metrics, and bus publishing utilities for agents."""

    name: str = "BaseAgent"
    system_prompt: str = ""

    def __init__(
        self,
        bus: AbstractMessageBus,
        tools: ToolRegistry,
        memory: IncidentMemory,
    ) -> None:
        self.bus = bus
        self.tools = tools
        self.memory = memory
        self.logger = logging.getLogger(f"factorymind.agent.{self.name}")
        self.metrics = AgentMetricSnapshot(agent_name=self.name)
        self._total_latency_ms: float = 0.0
        self.status: str = "IDLE"
        self.last_summary: str = "Standby"

    @abstractmethod
    def register_subscriptions(self) -> None:
        """Subscribe this agent's handlers to the message bus."""

    def _record_call(self, latency_ms: float, tokens: int = 0, mode: str = "OFFLINE", error: bool = False) -> None:
        self.metrics.calls += 1
        if error:
            self.metrics.errors += 1
        self._total_latency_ms += latency_ms
        self.metrics.last_latency_ms = round(latency_ms, 2)
        self.metrics.avg_latency_ms = round(self._total_latency_ms / self.metrics.calls, 2)
        self.metrics.tokens_used += tokens
        self.metrics.llm_mode = mode

    async def emit_activity(
        self,
        correlation_id: str,
        summary: str,
        tools_called: list[str] | None = None,
        rag_sources: list[str] | None = None,
        recalled_memories: list[str] | None = None,
        llm_mode: str = "OFFLINE",
        latency_ms: float = 0.0,
        extra: dict[str, Any] | None = None,
    ) -> None:
        """Publish an observability/UI activity event onto the message bus."""
        self.last_summary = summary
        await self.bus.publish(
            MessageEnvelope(
                correlation_id=correlation_id,
                sender=self.name,
                recipient="DashboardUI",
                topic="agent.activity",
                type="AgentActivity",
                payload={
                    "agent": self.name,
                    "summary": summary,
                    "tools_called": tools_called or [],
                    "rag_sources": rag_sources or [],
                    "recalled_memories": recalled_memories or [],
                    "llm_mode": llm_mode,
                    "latency_ms": round(latency_ms, 2),
                    "extra": extra or {},
                },
            )
        )

    @staticmethod
    def _now_ms() -> float:
        return time.perf_counter() * 1000.0
