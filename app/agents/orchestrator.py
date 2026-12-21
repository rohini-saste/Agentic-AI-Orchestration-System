"""OrchestrationAgent: owns incident state machine, human approval gate, and execution."""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from app.agents.base_agent import BaseAgent
from app.schemas import (
    ActionType,
    AnomalyEvent,
    DecisionResult,
    HumanApprovalPayload,
    IncidentRecord,
    IncidentState,
    MachineStatus,
    MessageEnvelope,
    PredictionResult,
    ProposedAction,
    Severity,
    StateTransition,
    utc_now,
)
from app.simulator.factory import FactorySimulator
from app.workflow import transition_incident


class OrchestrationAgent(BaseAgent):
    """Coordinator agent managing incident lifecycle, HITL approvals, and MES/CMMS execution."""

    name = "OrchestrationAgent"
    system_prompt = (
        "You are OrchestrationAgent, the central coordinator for FactoryMind. "
        "You manage incident state transitions, enforce human-in-the-loop approval gates "
        "for critical actions, execute approved actions via MES/CMMS, and maintain the audit trail."
    )

    def __init__(
        self,
        *args: Any,
        simulator: FactorySimulator,
        on_state_change: Callable[[], Awaitable[None]] | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.simulator = simulator
        self.on_state_change = on_state_change
        self.incidents: dict[str, IncidentRecord] = {}

    def register_subscriptions(self) -> None:
        self.bus.subscribe("anomaly.detected", self.handle_anomaly_detected)
        self.bus.subscribe("prediction.ready", self.handle_prediction_ready)
        self.bus.subscribe("decision.ready", self.handle_decision_ready)
        self.bus.subscribe("incident.approval", self.handle_human_approval)

    def _record_transition(
        self,
        record: IncidentRecord,
        to_state: IncidentState,
        actor: str,
        reason: str,
    ) -> None:
        tr = transition_incident(record, to_state=to_state, actor=actor, reason=reason)
        self.memory.log_transition(
            incident_id=record.incident_id,
            from_state=tr.from_state.value if tr.from_state else None,
            to_state=tr.to_state.value,
            actor=tr.actor,
            reason=tr.reason,
            timestamp=tr.timestamp.isoformat(),
        )
        self.memory.save_incident(record)

    async def handle_anomaly_detected(self, envelope: MessageEnvelope) -> None:
        t0 = self._now_ms()
        anomaly = AnomalyEvent.model_validate(envelope.payload)

        # Avoid creating duplicate active incidents for a machine already awaiting approval
        for existing in self.incidents.values():
            if existing.machine_id == anomaly.machine_id and existing.state in (
                IncidentState.DETECTED,
                IncidentState.ANALYZED,
                IncidentState.DECIDED,
                IncidentState.AWAITING_APPROVAL,
                IncidentState.EXECUTING,
            ):
                return

        now = utc_now()
        init_tr = StateTransition(
            from_state=None,
            to_state=IncidentState.DETECTED,
            actor="MonitoringAgent",
            reason=f"Detected {anomaly.severity.value} {anomaly.suspected_fault}",
            timestamp=now,
        )
        record = IncidentRecord(
            incident_id=anomaly.incident_id,
            correlation_id=envelope.correlation_id,
            machine_id=anomaly.machine_id,
            line_id=anomaly.line_id,
            severity=anomaly.severity,
            state=IncidentState.DETECTED,
            anomaly=anomaly,
            transitions=[init_tr],
            created_at=now,
            updated_at=now,
        )
        self.incidents[record.incident_id] = record
        self.memory.log_transition(
            record.incident_id, None, IncidentState.DETECTED.value,
            init_tr.actor, init_tr.reason, now.isoformat(),
        )
        self.memory.save_incident(record)

        # Update machine visual status
        m_state = self.simulator.machines.get(anomaly.machine_id)
        if m_state:
            m_state.status = (
                MachineStatus.CRITICAL if anomaly.severity == Severity.CRITICAL else MachineStatus.WARNING
            )
            m_state.active_incident_id = anomaly.incident_id

        latency = self._now_ms() - t0
        self._record_call(latency, mode="OFFLINE")
        if self.on_state_change:
            await self.on_state_change()

    async def handle_prediction_ready(self, envelope: MessageEnvelope) -> None:
        prediction = PredictionResult.model_validate(envelope.payload["prediction"])
        record = self.incidents.get(prediction.incident_id)
        if not record:
            return
        record.prediction = prediction
        self._record_transition(
            record,
            IncidentState.ANALYZED,
            "PredictiveAgent",
            f"Risk={prediction.failure_risk_score:.2f}, RUL={prediction.rul_hours:.1f}h ({prediction.failure_mode})",
        )
        m_state = self.simulator.machines.get(record.machine_id)
        if m_state:
            m_state.risk_score = prediction.failure_risk_score
            m_state.rul_hours = prediction.rul_hours
        if self.on_state_change:
            await self.on_state_change()

    async def handle_decision_ready(self, envelope: MessageEnvelope) -> None:
        t0 = self._now_ms()
        decision = DecisionResult.model_validate(envelope.payload)
        record = self.incidents.get(decision.incident_id)
        if not record:
            return

        record.decision = decision
        self._record_transition(
            record,
            IncidentState.DECIDED,
            "DecisionAgent",
            f"Primary action '{decision.primary_action.action_type.value}' validated ({decision.primary_action.rule_id})",
        )

        m_state = self.simulator.machines.get(record.machine_id)
        if m_state:
            m_state.recommended_action = decision.primary_action.action_type.value

        if decision.requires_human_approval:
            self._record_transition(
                record,
                IncidentState.AWAITING_APPROVAL,
                self.name,
                "Paused at human-in-the-loop safety gate awaiting supervisor approval",
            )
            latency = self._now_ms() - t0
            self._record_call(latency, mode=decision.llm_mode)
            await self.emit_activity(
                correlation_id=envelope.correlation_id,
                summary=(
                    f"Incident {record.incident_id} PAUSED at approval gate for "
                    f"'{decision.primary_action.action_type.value}' on {record.machine_id}"
                ),
                tools_called=["workflow_state_machine"],
                llm_mode=decision.llm_mode,
                latency_ms=latency,
                extra={"incident_id": record.incident_id, "state": record.state.value},
            )
            if self.on_state_change:
                await self.on_state_change()
            return

        # Autonomous execution path (e.g., WARNING / LOW-risk actions)
        record.human_decision = "AUTO"
        await self._execute_actions(record, decision.recommended_actions[:2], envelope.correlation_id)

    async def handle_human_approval(self, envelope: MessageEnvelope) -> None:
        t0 = self._now_ms()
        incident_id = envelope.payload["incident_id"]
        approval = HumanApprovalPayload.model_validate(envelope.payload["approval"])
        record = self.incidents.get(incident_id)
        if not record or record.state != IncidentState.AWAITING_APPROVAL:
            return

        record.human_decision = approval.decision
        record.human_notes = approval.notes

        if approval.decision == "REJECT":
            self._record_transition(
                record,
                IncidentState.REJECTED,
                approval.approver,
                f"Rejected by {approval.approver}: {approval.notes or 'No reason provided'}",
            )
            await self.emit_activity(
                correlation_id=record.correlation_id,
                summary=f"Incident {incident_id} REJECTED by {approval.approver}",
                tools_called=["human_approval_gate"],
                latency_ms=self._now_ms() - t0,
            )
            if self.on_state_change:
                await self.on_state_change()
            return

        assert record.decision is not None
        actions_to_run = list(record.decision.recommended_actions[:2])
        if approval.decision == "MODIFY" and approval.modified_action is not None:
            actions_to_run[0] = ProposedAction(
                action_type=approval.modified_action,
                target_machine_id=record.machine_id,
                target_line_id=record.line_id,
                parameters={"speed_percent": 60} if approval.modified_action == ActionType.REDUCE_LINE_SPEED else {},
                rationale=f"Modified by {approval.approver}: {approval.notes}",
                estimated_downtime_min=5.0,
                estimated_cost_usd=200.0,
                risk_level="MEDIUM",
                requires_human_approval=False,
                rule_id="HUMAN_OVERRIDE",
            )

        await self._execute_actions(record, actions_to_run, record.correlation_id, actor=approval.approver)

    async def _execute_actions(
        self,
        record: IncidentRecord,
        actions: list[ProposedAction],
        correlation_id: str,
        actor: str = "OrchestrationAgent",
    ) -> None:
        t0 = self._now_ms()
        self._record_transition(
            record,
            IncidentState.EXECUTING,
            actor,
            f"Executing {len(actions)} approved action(s)",
        )

        tools_used: list[str] = []
        results: list[dict[str, Any]] = []
        try:
            for act in actions:
                res = await self._run_single_action(record, act)
                results.append(res)
                tools_used.append(act.action_type.value)

            record.execution_results = results
            self._record_transition(
                record,
                IncidentState.RESOLVED,
                self.name,
                f"Executed {', '.join(tools_used)} successfully",
            )
        except Exception as exc:
            record.execution_results = results + [{"status": "ERROR", "error": str(exc)}]
            self._record_transition(
                record,
                IncidentState.FAILED,
                self.name,
                f"Execution failed: {exc}",
            )

        latency = self._now_ms() - t0
        self._record_call(latency, mode="OFFLINE")
        await self.emit_activity(
            correlation_id=correlation_id,
            summary=f"Incident {record.incident_id} {record.state.value}: executed {', '.join(tools_used)}",
            tools_called=tools_used,
            latency_ms=latency,
            extra={"incident_id": record.incident_id, "state": record.state.value},
        )
        if self.on_state_change:
            await self.on_state_change()

    async def _run_single_action(self, record: IncidentRecord, act: ProposedAction) -> dict[str, Any]:
        if act.action_type == ActionType.STOP_LINE:
            return await self.tools.invoke("stop_line", line_id=act.target_line_id, reason=act.rationale)
        if act.action_type == ActionType.REDUCE_LINE_SPEED:
            speed = int(act.parameters.get("speed_percent", 60))
            return await self.tools.invoke(
                "set_line_speed", line_id=act.target_line_id, speed_percent=speed, reason=act.rationale
            )
        if act.action_type == ActionType.CREATE_WORK_ORDER:
            return await self.tools.invoke(
                "create_work_order",
                machine_id=act.target_machine_id,
                line_id=act.target_line_id,
                priority=str(act.parameters.get("priority", "HIGH")),
                summary=str(act.parameters.get("summary", act.rationale[:100])),
                incident_id=record.incident_id,
            )
        if act.action_type == ActionType.DISPATCH_ROBOT:
            return await self.tools.invoke(
                "dispatch_robot",
                machine_id=act.target_machine_id,
                task=str(act.parameters.get("task", "Diagnostic scan")),
            )
        return await self.tools.invoke(
            "notify_technician",
            machine_id=act.target_machine_id,
            severity=record.severity.value,
            message=str(act.parameters.get("message", act.rationale[:120])),
        )
