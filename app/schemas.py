"""Typed Pydantic schemas for telemetry, agents, message bus, and workflows."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Severity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class MachineType(str, Enum):
    CNC_MILL = "cnc_mill"
    ROBOTIC_ARM = "robotic_arm"
    CONVEYOR = "conveyor"
    HYDRAULIC_PRESS = "hydraulic_press"
    VISION_CAMERA = "vision_camera"


class MachineStatus(str, Enum):
    HEALTHY = "HEALTHY"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    STOPPED = "STOPPED"
    MAINTENANCE = "MAINTENANCE"


class FaultType(str, Enum):
    BEARING_WEAR = "bearing_wear"
    OVERHEATING = "overheating"
    MOTOR_OVERLOAD = "motor_overload"
    HYDRAULIC_PRESSURE_DROP = "hydraulic_pressure_drop"
    VISION_DEFECT_SPIKE = "vision_defect_spike"
    CONVEYOR_JAM = "conveyor_jam"


class IncidentState(str, Enum):
    DETECTED = "DETECTED"
    ANALYZED = "ANALYZED"
    DECIDED = "DECIDED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    RESOLVED = "RESOLVED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"


class ActionType(str, Enum):
    STOP_LINE = "stop_line"
    REDUCE_LINE_SPEED = "reduce_line_speed"
    CREATE_WORK_ORDER = "create_work_order"
    DISPATCH_ROBOT = "dispatch_robot"
    NOTIFY_TECHNICIAN = "notify_technician"


class TelemetryReading(BaseModel):
    """Single 1 Hz sensor reading from a factory machine."""

    timestamp: datetime = Field(default_factory=utc_now)
    machine_id: str
    line_id: str
    machine_type: MachineType
    temperature: float
    vibration: float
    motor_current: float
    pressure: float
    rpm: float
    throughput: float
    defect_rate: float
    speed_percent: int = 100
    status: MachineStatus = MachineStatus.HEALTHY
    active_fault: FaultType | None = None


class MessageEnvelope(BaseModel):
    """Typed pub/sub envelope passed across the async message bus."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    correlation_id: str = Field(default_factory=lambda: str(uuid4()))
    sender: str
    recipient: str = "broadcast"
    topic: str
    type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)


class AnomalyEvent(BaseModel):
    """Output of MonitoringAgent when an anomaly is detected."""

    incident_id: str = Field(default_factory=lambda: f"INC-{str(uuid4())[:8].upper()}")
    machine_id: str
    line_id: str
    machine_type: MachineType
    severity: Severity
    suspected_fault: str
    evidence: list[str]
    z_scores: dict[str, float] = Field(default_factory=dict)
    metrics_snapshot: dict[str, float] = Field(default_factory=dict)
    detected_at: datetime = Field(default_factory=utc_now)


class RagSource(BaseModel):
    """Retrieved knowledge-base chunk reference."""

    source: str
    score: float
    excerpt: str


class PredictionResult(BaseModel):
    """Output of PredictiveAgent."""

    incident_id: str
    machine_id: str
    line_id: str
    failure_risk_score: float = Field(ge=0.0, le=1.0)
    rul_hours: float = Field(ge=0.0)
    failure_mode: str
    confidence: float = Field(ge=0.0, le=1.0)
    trend_slope: dict[str, float] = Field(default_factory=dict)
    rag_sources: list[RagSource] = Field(default_factory=list)
    maintenance_recommendation: str
    summary: str


class ProposedAction(BaseModel):
    """Single corrective action proposed by DecisionAgent and validated by RulesEngine."""

    action_type: ActionType
    target_machine_id: str
    target_line_id: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    rationale: str
    estimated_downtime_min: float = Field(ge=0.0)
    estimated_cost_usd: float = Field(ge=0.0)
    risk_level: Literal["LOW", "MEDIUM", "HIGH"]
    requires_human_approval: bool
    rule_id: str


class MemoryRecallItem(BaseModel):
    """Past incident recalled from SQLite long-term memory."""

    incident_id: str
    machine_id: str
    failure_mode: str
    action_taken: str
    outcome: str
    similarity: float


class DecisionResult(BaseModel):
    """Output of DecisionAgent."""

    incident_id: str
    machine_id: str
    line_id: str
    severity: Severity
    recommended_actions: list[ProposedAction]
    primary_action: ProposedAction
    recalled_memories: list[MemoryRecallItem] = Field(default_factory=list)
    rag_sources: list[RagSource] = Field(default_factory=list)
    llm_mode: Literal["NVIDIA_NIM", "OFFLINE"]
    rationale: str
    requires_human_approval: bool


class StateTransition(BaseModel):
    """Audit trail entry for an incident workflow state change."""

    from_state: IncidentState | None = None
    to_state: IncidentState
    actor: str
    reason: str
    timestamp: datetime = Field(default_factory=utc_now)


class IncidentRecord(BaseModel):
    """Complete incident lifecycle record."""

    incident_id: str
    correlation_id: str
    machine_id: str
    line_id: str
    severity: Severity
    state: IncidentState
    anomaly: AnomalyEvent
    prediction: PredictionResult | None = None
    decision: DecisionResult | None = None
    transitions: list[StateTransition] = Field(default_factory=list)
    execution_results: list[dict[str, Any]] = Field(default_factory=list)
    human_decision: str | None = None
    human_notes: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class HumanApprovalPayload(BaseModel):
    """API payload for human-in-the-loop approval."""

    decision: Literal["APPROVE", "REJECT", "MODIFY"]
    modified_action: ActionType | None = None
    notes: str = ""
    approver: str = "Floor Supervisor"


class FaultInjectionRequest(BaseModel):
    """API payload to inject a fault into a specific machine."""

    machine_id: str
    fault_type: FaultType
    severity_bias: float = Field(default=1.0, ge=0.3, le=2.0)


class AgentMetricSnapshot(BaseModel):
    """Per-agent observability metrics."""

    agent_name: str
    calls: int = 0
    errors: int = 0
    avg_latency_ms: float = 0.0
    last_latency_ms: float = 0.0
    tokens_used: int = 0
    llm_mode: str = "OFFLINE"
