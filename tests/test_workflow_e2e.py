"""End-to-end workflow test across all 4 agents, HITL approval, and OpenUSD output."""

import pytest

from app.agents.decision import DecisionAgent
from app.agents.monitoring import MonitoringAgent
from app.agents.orchestrator import OrchestrationAgent
from app.agents.predictive import PredictiveAgent
from app.integrations.mock_cmms import MockCMMSClient
from app.integrations.mock_mes import MockMESClient
from app.memory import IncidentMemory
from app.message_bus import InProcessAsyncBus
from app.rag import KnowledgeBaseRAG
from app.rules_engine import RulesEngine
from app.schemas import (
    FaultType,
    HumanApprovalPayload,
    IncidentState,
    MessageEnvelope,
)
from app.simulator.factory import FactorySimulator
from app.tools import ToolRegistry
from digital_twin.usd_builder import write_usda_stage


@pytest.mark.asyncio
async def test_end_to_end_critical_workflow_with_approval(tmp_path) -> None:
    bus = InProcessAsyncBus()
    sim = FactorySimulator()
    rag = KnowledgeBaseRAG()
    rag.load_and_index_sync()
    mem = IncidentMemory(db_path=str(tmp_path / "e2e.db"))
    mes = MockMESClient(sim)
    cmms = MockCMMSClient(sim)
    tools = ToolRegistry(sim, rag, mem, mes, cmms)
    rules = RulesEngine()

    mon = MonitoringAgent(bus, tools, mem, cooldown_ticks=1)
    pred = PredictiveAgent(bus, tools, mem)
    dec = DecisionAgent(bus, tools, mem, rules_engine=rules)
    orch = OrchestrationAgent(bus, tools, mem, simulator=sim)

    for ag in (mon, pred, dec, orch):
        ag.register_subscriptions()

    # Warm up baseline
    for _ in range(10):
        sim.step()

    # Inject severe bearing wear
    sim.inject_fault("CNC_01", FaultType.BEARING_WEAR, severity_bias=2.0)
    sim.machines["CNC_01"].vib_offset = 6.0
    sim.machines["CNC_01"].temp_offset = 32.0
    readings = sim.step()
    cnc_reading = next(r for r in readings if r.machine_id == "CNC_01")

    # Deliver synchronously through the bus chain
    await bus.publish_and_deliver_sync(
        MessageEnvelope(
            sender="FactorySimulator",
            recipient="MonitoringAgent",
            topic="telemetry.reading",
            type="TelemetryReading",
            payload=cnc_reading.model_dump(mode="json"),
        )
    )
    # Drain queued messages in order using _queue
    while not bus._queue.empty():
        env = await bus._queue.get()
        await bus._deliver(env)
        bus._queue.task_done()

    assert len(orch.incidents) == 1
    inc = next(iter(orch.incidents.values()))
    assert inc.state == IncidentState.AWAITING_APPROVAL
    assert inc.decision is not None
    assert len(inc.decision.recalled_memories) >= 1

    # Human approves
    await bus.publish_and_deliver_sync(
        MessageEnvelope(
            correlation_id=inc.correlation_id,
            sender="HumanSupervisor",
            recipient="OrchestrationAgent",
            topic="incident.approval",
            type="HumanApproval",
            payload={
                "incident_id": inc.incident_id,
                "approval": HumanApprovalPayload(decision="APPROVE", notes="Confirmed").model_dump(mode="json"),
            },
        )
    )
    while not bus._queue.empty():
        env = await bus._queue.get()
        await bus._deliver(env)
        bus._queue.task_done()

    assert inc.state == IncidentState.RESOLVED
    assert len(mes.command_log) >= 1
    assert sim.machines["CNC_01"].stopped is True

    # Verify OpenUSD stage generation
    usd_path = write_usda_stage(sim.get_snapshot(), tmp_path / "factory.usda")
    usd_text = usd_path.read_text(encoding="utf-8")
    assert "#usda 1.0" in usd_text
    assert 'def Xform "CNC_01"' in usd_text
    assert 'factory:status = "STOPPED"' in usd_text
