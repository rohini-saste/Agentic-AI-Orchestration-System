"""DecisionAgent: combines prediction, RAG, memory, LLM reasoning, and YAML rules."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.agents.base_agent import BaseAgent
from app.llm_client import llm_client
from app.rules_engine import RulesEngine
from app.schemas import (
    ActionType,
    AnomalyEvent,
    DecisionResult,
    MemoryRecallItem,
    MessageEnvelope,
    PredictionResult,
    RagSource,
)


class _LLMDecisionProposal(BaseModel):
    """Structured JSON schema requested from NVIDIA Nemotron."""

    recommended_action: ActionType
    rationale: str = Field(min_length=10, max_length=600)


class DecisionAgent(BaseAgent):
    """Reasons over anomaly + prediction + RAG + memory; constrained by RulesEngine."""

    name = "DecisionAgent"
    system_prompt = (
        "You are DecisionAgent in FactoryMind, an industrial AI orchestration system. "
        "Synthesize telemetry anomaly evidence, RUL prediction, SOP knowledge base excerpts, "
        "and similar past incidents to propose the safest, most cost-effective corrective action."
    )

    def __init__(self, *args, rules_engine: RulesEngine, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.rules_engine = rules_engine

    def register_subscriptions(self) -> None:
        self.bus.subscribe("prediction.ready", self.handle_prediction)

    async def handle_prediction(self, envelope: MessageEnvelope) -> None:
        t0 = self._now_ms()
        self.status = "ACTIVE"

        anomaly = AnomalyEvent.model_validate(envelope.payload["anomaly"])
        prediction = PredictionResult.model_validate(envelope.payload["prediction"])

        # Tool 1: Recall similar past incidents from SQLite memory
        recalled_raw = await self.tools.invoke(
            "recall_incidents",
            machine_type=anomaly.machine_type.value,
            failure_mode=prediction.failure_mode,
            machine_id=anomaly.machine_id,
            exclude_incident_id=anomaly.incident_id,
        )
        recalled_memories = [MemoryRecallItem.model_validate(m) for m in recalled_raw]

        # Tool 2: Query safety & escalation policy in KB
        kb_raw = await self.tools.invoke(
            "query_knowledge_base",
            query=f"safety escalation approval policy {prediction.failure_mode} {anomaly.severity.value}",
            top_k=2,
        )
        rag_sources = prediction.rag_sources + [RagSource.model_validate(r) for r in kb_raw]

        # Build prompt for Nemotron (or deterministic offline fallback)
        user_prompt = (
            f"Machine: {anomaly.machine_id} ({anomaly.machine_type.value}) on {anomaly.line_id}\n"
            f"Severity: {anomaly.severity.value}\n"
            f"Failure Mode: {prediction.failure_mode} | Risk: {prediction.failure_risk_score:.2f} | RUL: {prediction.rul_hours:.1f}h\n"
            f"Evidence: {'; '.join(anomaly.evidence)}\n"
            f"Past Incidents: {[f'{m.incident_id}:{m.action_taken}->{m.outcome}' for m in recalled_memories]}\n"
            f"KB Guidance: {[s.excerpt[:120] for s in rag_sources[:2]]}\n"
            "Choose recommended_action from [stop_line, reduce_line_speed, create_work_order, dispatch_robot, notify_technician] "
            "and explain rationale concisely."
        )

        def _offline_fallback() -> _LLMDecisionProposal:
            rule = self.rules_engine.match_rule(anomaly.severity, prediction.rul_hours, prediction.failure_mode)
            act = ActionType(rule["required_action"])
            mem_note = (
                f" Recalled {len(recalled_memories)} similar incident(s) (e.g. {recalled_memories[0].incident_id})."
                if recalled_memories
                else ""
            )
            return _LLMDecisionProposal(
                recommended_action=act,
                rationale=(
                    f"Based on {anomaly.severity.value} {prediction.failure_mode} with RUL {prediction.rul_hours:.1f}h, "
                    f"proposing {act.value}.{mem_note}"
                ),
            )

        proposal, mode_used, tokens = await llm_client.generate_structured(
            system_prompt=self.system_prompt,
            user_prompt=user_prompt,
            response_model=_LLMDecisionProposal,
            fallback_fn=_offline_fallback,
        )

        # Constrain & validate against declarative YAML RulesEngine
        ranked_actions = self.rules_engine.validate_and_build_actions(
            severity=anomaly.severity,
            rul_hours=prediction.rul_hours,
            failure_mode=prediction.failure_mode,
            machine_id=anomaly.machine_id,
            line_id=anomaly.line_id,
            llm_proposed_action=proposal.recommended_action,
            llm_rationale=proposal.rationale,
        )
        primary = ranked_actions[0]
        requires_approval = any(a.requires_human_approval for a in ranked_actions[:1]) or primary.requires_human_approval

        decision = DecisionResult(
            incident_id=anomaly.incident_id,
            machine_id=anomaly.machine_id,
            line_id=anomaly.line_id,
            severity=anomaly.severity,
            recommended_actions=ranked_actions,
            primary_action=primary,
            recalled_memories=recalled_memories,
            rag_sources=rag_sources,
            llm_mode="NVIDIA_NIM" if mode_used == "NVIDIA_NIM" else "OFFLINE",
            rationale=primary.rationale,
            requires_human_approval=requires_approval,
        )

        latency = self._now_ms() - t0
        self._record_call(latency, tokens=tokens, mode=decision.llm_mode)

        await self.emit_activity(
            correlation_id=envelope.correlation_id,
            summary=(
                f"Decided '{primary.action_type.value}' for {decision.machine_id} "
                f"(approval_required={requires_approval}, rule={primary.rule_id})"
            ),
            tools_called=["recall_incidents", "query_knowledge_base", "rules_engine"],
            rag_sources=[s.source for s in rag_sources[:3]],
            recalled_memories=[f"{m.incident_id} ({m.failure_mode})" for m in recalled_memories],
            llm_mode=decision.llm_mode,
            latency_ms=latency,
            extra={"incident_id": decision.incident_id, "action": primary.action_type.value},
        )

        await self.bus.publish(
            MessageEnvelope(
                correlation_id=envelope.correlation_id,
                sender=self.name,
                recipient="OrchestrationAgent",
                topic="decision.ready",
                type="DecisionResult",
                payload=decision.model_dump(mode="json"),
            )
        )
