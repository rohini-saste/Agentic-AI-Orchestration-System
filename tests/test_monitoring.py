"""Tests for MonitoringAgent anomaly detection."""

from app.agents.monitoring import MonitoringAgent
from app.memory import IncidentMemory
from app.message_bus import InProcessAsyncBus
from app.rag import KnowledgeBaseRAG
from app.schemas import MachineType, Severity, TelemetryReading
from app.simulator.factory import FactorySimulator
from app.integrations.mock_cmms import MockCMMSClient
from app.integrations.mock_mes import MockMESClient
from app.tools import ToolRegistry


def _make_monitoring(tmp_path) -> MonitoringAgent:
    bus = InProcessAsyncBus()
    sim = FactorySimulator()
    rag = KnowledgeBaseRAG()
    mem = IncidentMemory(db_path=str(tmp_path / "test.db"))
    tools = ToolRegistry(sim, rag, mem, MockMESClient(sim), MockCMMSClient(sim))
    return MonitoringAgent(bus, tools, mem)


def test_monitoring_detects_critical_bearing_wear(tmp_path) -> None:
    agent = _make_monitoring(tmp_path)
    history = [
        TelemetryReading(
            machine_id="CNC_01",
            line_id="Line_1",
            machine_type=MachineType.CNC_MILL,
            temperature=52.0 + i * 0.1,
            vibration=1.4 + i * 0.02,
            motor_current=18.5,
            pressure=6.2,
            rpm=11200.0,
            throughput=52.0,
            defect_rate=0.7,
        )
        for i in range(12)
    ]
    faulty = TelemetryReading(
        machine_id="CNC_01",
        line_id="Line_1",
        machine_type=MachineType.CNC_MILL,
        temperature=90.5,
        vibration=7.2,
        motor_current=28.0,
        pressure=6.2,
        rpm=11100.0,
        throughput=50.0,
        defect_rate=1.2,
    )
    history.append(faulty)
    anomaly = agent.evaluate_reading(faulty, history)

    assert anomaly is not None
    assert anomaly.severity == Severity.CRITICAL
    assert anomaly.suspected_fault == "bearing_wear"
    assert len(anomaly.evidence) >= 2
