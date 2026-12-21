"""FastAPI backend, WebSocket server, and agent orchestration runtime for FactoryMind."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.agents.decision import DecisionAgent
from app.agents.monitoring import MonitoringAgent
from app.agents.orchestrator import OrchestrationAgent
from app.agents.predictive import PredictiveAgent
from app.config import settings
from app.integrations.mock_cmms import MockCMMSClient
from app.integrations.mock_mes import MockMESClient
from app.llm_client import llm_client
from app.memory import IncidentMemory
from app.message_bus import InProcessAsyncBus
from app.rag import KnowledgeBaseRAG
from app.rules_engine import RulesEngine
from app.schemas import (
    FaultInjectionRequest,
    FaultType,
    HumanApprovalPayload,
    MessageEnvelope,
)
from app.simulator.factory import FactorySimulator
from app.tools import ToolRegistry
from digital_twin.usd_builder import write_usda_stage

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("factorymind.main")

STATIC_DIR = Path(__file__).resolve().parent / "static"


class FactoryMindRuntime:
    """Holds all live runtime components for FactoryMind."""

    def __init__(self) -> None:
        self.bus = InProcessAsyncBus()
        self.memory = IncidentMemory()
        self.rag = KnowledgeBaseRAG()
        self.rag.load_and_index_sync()
        self.simulator = FactorySimulator()
        self.mes = MockMESClient(self.simulator)
        self.cmms = MockCMMSClient(self.simulator)
        self.tools = ToolRegistry(self.simulator, self.rag, self.memory, self.mes, self.cmms)
        self.rules_engine = RulesEngine()

        self.monitoring_agent = MonitoringAgent(self.bus, self.tools, self.memory)
        self.predictive_agent = PredictiveAgent(self.bus, self.tools, self.memory)
        self.decision_agent = DecisionAgent(
            self.bus, self.tools, self.memory, rules_engine=self.rules_engine
        )
        self.orchestrator = OrchestrationAgent(
            self.bus,
            self.tools,
            self.memory,
            simulator=self.simulator,
            on_state_change=self._on_incident_state_change,
        )

        self.agents = [
            self.monitoring_agent,
            self.predictive_agent,
            self.decision_agent,
            self.orchestrator,
        ]
        self.ws_clients: set[WebSocket] = set()
        self._sim_task: asyncio.Task[None] | None = None
        self._running = False

    async def start(self) -> None:
        """Start bus, upgrade RAG if NVIDIA key is available, and launch simulator loop."""
        for agent in self.agents:
            agent.register_subscriptions()
        self.bus.add_observer(self._on_bus_message)
        await self.bus.start()
        await self.rag.build_nim_index_if_available()

        # Pre-warm 10 baseline ticks so rolling z-score windows are ready immediately
        for _ in range(10):
            self.simulator.step()
        self._sync_usd()

        self._running = True
        self._sim_task = asyncio.create_task(self._simulator_loop(), name="factory-sim-loop")
        logger.info(
            "FactoryMind started | LLM Mode: %s | Model: %s | KB Chunks: %d",
            llm_client.active_mode,
            llm_client.model_name,
            len(self.rag.chunks),
        )

    async def stop(self) -> None:
        self._running = False
        if self._sim_task is not None:
            self._sim_task.cancel()
            try:
                await self._sim_task
            except asyncio.CancelledError:
                pass
        await self.bus.stop()

    def _sync_usd(self) -> None:
        try:
            write_usda_stage(self.simulator.get_snapshot(), settings.usd_output_path)
        except Exception as exc:
            logger.warning("Failed to write OpenUSD stage: %s", exc)

    async def _on_incident_state_change(self) -> None:
        self._sync_usd()
        await self.broadcast({"type": "state_update", "data": self.build_dashboard_payload()})

    async def _on_bus_message(self, envelope: MessageEnvelope) -> None:
        # Forward agent-to-agent and activity events to WebSocket UI
        if envelope.topic == "telemetry.reading":
            return
        await self.broadcast({
            "type": "bus_event",
            "data": envelope.model_dump(mode="json"),
        })

    async def _simulator_loop(self) -> None:
        while self._running:
            try:
                readings = self.simulator.step()
                for reading in readings:
                    await self.bus.publish(
                        MessageEnvelope(
                            sender="FactorySimulator",
                            recipient="MonitoringAgent",
                            topic="telemetry.reading",
                            type="TelemetryReading",
                            payload=reading.model_dump(mode="json"),
                        )
                    )
                if self.simulator.tick_count % 5 == 0:
                    self._sync_usd()
                await self.broadcast({"type": "tick", "data": self.build_dashboard_payload()})
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.exception("Simulator loop error: %s", exc)
            await asyncio.sleep(settings.simulator_tick_seconds)

    def build_dashboard_payload(self) -> dict[str, Any]:
        """Bundle factory snapshot, active incidents, and agent metrics for UI."""
        active_incidents = [
            inc.model_dump(mode="json")
            for inc in sorted(
                self.orchestrator.incidents.values(),
                key=lambda x: x.updated_at,
                reverse=True,
            )[:15]
        ]
        return {
            "llm_mode": llm_client.active_mode,
            "model_name": llm_client.model_name,
            "factory": self.simulator.get_snapshot(),
            "active_incidents": active_incidents,
            "agents": [a.metrics.model_dump(mode="json") | {"status": a.status, "last_summary": a.last_summary} for a in self.agents],
            "mes_commands": self.mes.command_log[-10:],
            "cmms_work_orders": self.cmms.work_orders[-10:],
        }

    async def broadcast(self, message: dict[str, Any]) -> None:
        if not self.ws_clients:
            return
        stale: list[WebSocket] = []
        for ws in list(self.ws_clients):
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.ws_clients.discard(ws)


runtime = FactoryMindRuntime()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await runtime.start()
    try:
        yield
    finally:
        await runtime.stop()


app = FastAPI(
    title="FactoryMind: Agentic AI Smart Factory Orchestration",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def serve_dashboard() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "llm_mode": llm_client.active_mode,
        "model_name": llm_client.model_name,
        "kb_chunks": len(runtime.rag.chunks),
        "rag_mode": runtime.rag._index_mode,
        "tick": runtime.simulator.tick_count,
    }


@app.get("/api/factory")
async def get_factory() -> dict[str, Any]:
    return runtime.simulator.get_snapshot()


@app.get("/api/telemetry/{machine_id}")
async def get_machine_telemetry(machine_id: str, limit: int = 60) -> list[dict[str, Any]]:
    if machine_id not in runtime.simulator.machines:
        raise HTTPException(status_code=404, detail=f"Machine {machine_id} not found")
    return [r.model_dump(mode="json") for r in runtime.simulator.get_history(machine_id, limit=limit)]


@app.get("/api/incidents")
async def list_incidents() -> dict[str, Any]:
    return {
        "active": [inc.model_dump(mode="json") for inc in runtime.orchestrator.incidents.values()],
        "history": runtime.memory.list_incidents(limit=50),
    }


@app.get("/api/incidents/{incident_id}")
async def get_incident(incident_id: str) -> dict[str, Any]:
    inc = runtime.orchestrator.incidents.get(incident_id)
    if not inc:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    return inc.model_dump(mode="json")


@app.post("/api/incidents/{incident_id}/approve")
async def approve_incident(incident_id: str, payload: HumanApprovalPayload) -> dict[str, Any]:
    if incident_id not in runtime.orchestrator.incidents:
        raise HTTPException(status_code=404, detail=f"Incident {incident_id} not found")
    await runtime.bus.publish(
        MessageEnvelope(
            correlation_id=runtime.orchestrator.incidents[incident_id].correlation_id,
            sender="HumanSupervisor",
            recipient="OrchestrationAgent",
            topic="incident.approval",
            type="HumanApproval",
            payload={"incident_id": incident_id, "approval": payload.model_dump(mode="json")},
        )
    )
    return {"status": "submitted", "incident_id": incident_id, "decision": payload.decision}


@app.post("/api/inject-fault")
async def inject_fault(req: FaultInjectionRequest) -> dict[str, Any]:
    if req.machine_id not in runtime.simulator.machines:
        raise HTTPException(status_code=404, detail=f"Unknown machine {req.machine_id}")
    runtime.monitoring_agent.reset_cooldown(req.machine_id)
    runtime.simulator.inject_fault(req.machine_id, req.fault_type, req.severity_bias)
    return {"status": "injected", "machine_id": req.machine_id, "fault_type": req.fault_type.value}


@app.post("/api/random-incidents")
async def toggle_random_incidents(enabled: bool | None = None) -> dict[str, Any]:
    if enabled is None:
        runtime.simulator.random_incidents_enabled = not runtime.simulator.random_incidents_enabled
    else:
        runtime.simulator.random_incidents_enabled = enabled
    return {"random_incidents_enabled": runtime.simulator.random_incidents_enabled}


@app.post("/api/demo-scenario")
async def run_demo_scenario() -> dict[str, Any]:
    """Trigger the scripted end-to-end demo story (Line 1 CNC_01 Bearing Wear)."""
    runtime.monitoring_agent.reset_cooldown("CNC_01")
    runtime.simulator.clear_fault("CNC_01")
    # Pre-seed rapid bearing wear so it reaches CRITICAL within ~4 ticks
    runtime.simulator.inject_fault("CNC_01", FaultType.BEARING_WEAR, severity_bias=1.8)
    state = runtime.simulator.machines["CNC_01"]
    state.vib_offset = 4.6
    state.temp_offset = 26.0
    return {
        "status": "started",
        "scenario": "Line 1 CNC_01 Spindle Bearing Wear (Critical Escalation)",
        "machine_id": "CNC_01",
    }


@app.post("/api/reset")
async def reset_factory() -> dict[str, Any]:
    for line_id in ("Line_1", "Line_2", "Line_3"):
        runtime.simulator.resume_line(line_id)
    runtime.simulator.robot_state = {
        "robot_id": "FM-BOT-01",
        "status": "IDLE",
        "target_machine_id": None,
        "position": [0.0, 0.0, 11.0],
        "task": "Charging at dock",
    }
    runtime._sync_usd()
    await runtime.broadcast({"type": "state_update", "data": runtime.build_dashboard_payload()})
    return {"status": "reset"}


@app.get("/api/agents")
async def get_agents() -> list[dict[str, Any]]:
    return [
        a.metrics.model_dump(mode="json") | {"status": a.status, "last_summary": a.last_summary}
        for a in runtime.agents
    ]


@app.get("/api/messages")
async def get_messages(limit: int = 50) -> list[dict[str, Any]]:
    return runtime.bus.get_recent_messages(limit=limit)


@app.get("/api/audit-export")
async def export_audit() -> JSONResponse:
    return JSONResponse(
        content={
            "audit_trail": runtime.memory.export_audit_trail(),
            "incidents": runtime.memory.list_incidents(limit=100),
        }
    )


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    runtime.ws_clients.add(ws)
    try:
        await ws.send_json({"type": "init", "data": runtime.build_dashboard_payload()})
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        runtime.ws_clients.discard(ws)
    except Exception:
        runtime.ws_clients.discard(ws)
