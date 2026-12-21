"""Tool registry with JSON schemas for autonomous agent tool-calling."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from app.integrations.mock_cmms import MockCMMSClient
from app.integrations.mock_mes import MockMESClient
from app.memory import IncidentMemory
from app.rag import KnowledgeBaseRAG
from app.simulator.factory import FactorySimulator


@dataclass
class ToolDefinition:
    """Registered tool with JSON schema and async callable."""

    name: str
    description: str
    parameters_schema: dict[str, Any]
    handler: Callable[..., Awaitable[Any]]


class ToolRegistry:
    """Central tool registry used by FactoryMind agents."""

    def __init__(
        self,
        simulator: FactorySimulator,
        rag: KnowledgeBaseRAG,
        memory: IncidentMemory,
        mes: MockMESClient,
        cmms: MockCMMSClient,
    ) -> None:
        self.simulator = simulator
        self.rag = rag
        self.memory = memory
        self.mes = mes
        self.cmms = cmms
        self._tools: dict[str, ToolDefinition] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        self.register(
            ToolDefinition(
                name="get_telemetry",
                description="Fetch recent 1 Hz telemetry history for a machine.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "machine_id": {"type": "string"},
                        "limit": {"type": "integer", "default": 20},
                    },
                    "required": ["machine_id"],
                },
                handler=self._tool_get_telemetry,
            )
        )
        self.register(
            ToolDefinition(
                name="query_knowledge_base",
                description="Semantic RAG search over equipment manuals, SOPs, and safety policies.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "top_k": {"type": "integer", "default": 3},
                    },
                    "required": ["query"],
                },
                handler=self._tool_query_kb,
            )
        )
        self.register(
            ToolDefinition(
                name="recall_incidents",
                description="Recall similar past incidents from SQLite long-term memory.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "machine_type": {"type": "string"},
                        "failure_mode": {"type": "string"},
                        "machine_id": {"type": "string"},
                        "exclude_incident_id": {"type": "string"},
                    },
                    "required": ["machine_type", "failure_mode"],
                },
                handler=self._tool_recall_incidents,
            )
        )
        self.register(
            ToolDefinition(
                name="create_work_order",
                description="Create a maintenance work order in CMMS.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "machine_id": {"type": "string"},
                        "line_id": {"type": "string"},
                        "priority": {"type": "string"},
                        "summary": {"type": "string"},
                        "incident_id": {"type": "string"},
                    },
                    "required": ["machine_id", "line_id", "priority", "summary"],
                },
                handler=self.cmms.create_work_order,
            )
        )
        self.register(
            ToolDefinition(
                name="set_line_speed",
                description="Set production line speed percentage (30-100%) in MES.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "line_id": {"type": "string"},
                        "speed_percent": {"type": "integer"},
                        "reason": {"type": "string"},
                    },
                    "required": ["line_id", "speed_percent"],
                },
                handler=self.mes.set_line_speed,
            )
        )
        self.register(
            ToolDefinition(
                name="stop_line",
                description="Halt a production line in MES.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "line_id": {"type": "string"},
                        "reason": {"type": "string"},
                    },
                    "required": ["line_id"],
                },
                handler=self.mes.stop_line,
            )
        )
        self.register(
            ToolDefinition(
                name="dispatch_robot",
                description="Dispatch mobile inspection robot FM-BOT-01 to a machine.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "machine_id": {"type": "string"},
                        "task": {"type": "string"},
                    },
                    "required": ["machine_id"],
                },
                handler=self.cmms.dispatch_robot,
            )
        )
        self.register(
            ToolDefinition(
                name="notify_technician",
                description="Send an alert to the floor technician.",
                parameters_schema={
                    "type": "object",
                    "properties": {
                        "machine_id": {"type": "string"},
                        "severity": {"type": "string"},
                        "message": {"type": "string"},
                    },
                    "required": ["machine_id", "severity", "message"],
                },
                handler=self.cmms.notify_technician,
            )
        )

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def list_schemas(self) -> list[dict[str, Any]]:
        """Return OpenAI-style tool schemas for inspection or LLM prompting."""
        return [
            {
                "name": t.name,
                "description": t.description,
                "parameters": t.parameters_schema,
            }
            for t in self._tools.values()
        ]

    async def invoke(self, name: str, **kwargs: Any) -> Any:
        """Invoke a registered tool by name."""
        if name not in self._tools:
            raise KeyError(f"Unknown tool: {name}")
        return await self._tools[name].handler(**kwargs)

    async def _tool_get_telemetry(self, machine_id: str, limit: int = 20) -> list[dict[str, Any]]:
        history = self.simulator.get_history(machine_id, limit=limit)
        return [r.model_dump(mode="json") for r in history]

    async def _tool_query_kb(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        sources = await self.rag.query(query, top_k=top_k)
        return [s.model_dump(mode="json") for s in sources]

    async def _tool_recall_incidents(
        self,
        machine_type: str,
        failure_mode: str,
        machine_id: str | None = None,
        exclude_incident_id: str | None = None,
    ) -> list[dict[str, Any]]:
        items = self.memory.recall_similar(
            machine_type,
            failure_mode,
            machine_id=machine_id,
            exclude_incident_id=exclude_incident_id,
        )
        return [i.model_dump(mode="json") for i in items]
