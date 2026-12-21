"""Tests for PredictiveAgent RUL estimation and RAG retrieval."""

import pytest

from app.agents.predictive import PredictiveAgent
from app.integrations.mock_cmms import MockCMMSClient
from app.integrations.mock_mes import MockMESClient
from app.memory import IncidentMemory
from app.message_bus import InProcessAsyncBus
from app.rag import KnowledgeBaseRAG
from app.schemas import AnomalyEvent, MachineType, Severity
from app.simulator.factory import FactorySimulator
from app.tools import ToolRegistry


@pytest.mark.asyncio
async def test_predictive_rul_and_rag(tmp_path) -> None:
    bus = InProcessAsyncBus()
    sim = FactorySimulator()
    rag = KnowledgeBaseRAG()
    rag.load_and_index_sync()
    mem = IncidentMemory(db_path=str(tmp_path / "test.db"))
    tools = ToolRegistry(sim, rag, mem, MockMESClient(sim), MockCMMSClient(sim))
    agent = PredictiveAgent(bus, tools, mem)

    anomaly = AnomalyEvent(
        machine_id="CNC_01",
        line_id="Line_1",
        machine_type=MachineType.CNC_MILL,
        severity=Severity.CRITICAL,
        suspected_fault="bearing_wear",
        evidence=["vibration=7.2 >= critical 6.5"],
        metrics_snapshot={"vibration": 7.2, "temperature": 89.0},
    )
    hist = [{"vibration": 2.0 + i * 0.6, "temperature": 55.0 + i * 2.5} for i in range(10)]
    sources = await rag.query("cnc_mill bearing_wear spindle vibration", top_k=3)
    pred = agent.compute_prediction(anomaly, hist, sources)

    assert pred.failure_mode == "bearing_wear"
    assert pred.rul_hours < 2.0
    assert pred.failure_risk_score > 0.75
    assert len(pred.rag_sources) >= 1
