"""PredictiveAgent: computes failure risk, RUL trend extrapolation, and RAG diagnostics."""

from __future__ import annotations

from typing import Any

import numpy as np

from app.agents.base_agent import BaseAgent
from app.schemas import (
    AnomalyEvent,
    MessageEnvelope,
    PredictionResult,
    RagSource,
    Severity,
)


_FAILURE_LIMITS: dict[str, tuple[str, float, bool]] = {
    # fault -> (primary_metric, failure_threshold, is_upper_bound)
    "bearing_wear": ("vibration", 9.0, True),
    "overheating": ("temperature", 98.0, True),
    "motor_overload": ("motor_current", 42.0, True),
    "hydraulic_pressure_drop": ("pressure", 105.0, False),
    "vision_defect_spike": ("defect_rate", 12.0, True),
    "conveyor_jam": ("throughput", 5.0, False),
}


class PredictiveAgent(BaseAgent):
    """Estimates failure risk, Remaining Useful Life (RUL), and failure mode via trend + RAG."""

    name = "PredictiveAgent"
    system_prompt = (
        "You are PredictiveAgent in a smart factory. Given an anomaly event, recent "
        "telemetry history, and retrieved equipment manuals, compute failure risk, "
        "Remaining Useful Life (RUL), and a concise maintenance recommendation."
    )

    def register_subscriptions(self) -> None:
        self.bus.subscribe("anomaly.detected", self.handle_anomaly)

    async def handle_anomaly(self, envelope: MessageEnvelope) -> None:
        t0 = self._now_ms()
        self.status = "ACTIVE"
        anomaly = AnomalyEvent.model_validate(envelope.payload)

        # Tool 1: fetch recent telemetry
        telemetry_hist = await self.tools.invoke("get_telemetry", machine_id=anomaly.machine_id, limit=25)
        # Tool 2: RAG query over knowledge base
        kb_query = f"{anomaly.machine_type.value} {anomaly.suspected_fault} {' '.join(anomaly.evidence[:2])}"
        rag_raw = await self.tools.invoke("query_knowledge_base", query=kb_query, top_k=3)
        rag_sources = [RagSource.model_validate(item) for item in rag_raw]

        prediction = self.compute_prediction(anomaly, telemetry_hist, rag_sources)
        self.memory.set_short_term(anomaly.incident_id, "prediction", prediction.model_dump(mode="json"))

        latency = self._now_ms() - t0
        self._record_call(latency, tokens=0, mode="OFFLINE")

        await self.emit_activity(
            correlation_id=envelope.correlation_id,
            summary=(
                f"Predicted {prediction.failure_mode} on {prediction.machine_id}: "
                f"risk={prediction.failure_risk_score:.2f}, RUL={prediction.rul_hours:.1f}h "
                f"(conf={prediction.confidence:.0%})"
            ),
            tools_called=["get_telemetry", "query_knowledge_base"],
            rag_sources=[s.source for s in rag_sources],
            latency_ms=latency,
            extra={"incident_id": anomaly.incident_id, "rul_hours": prediction.rul_hours},
        )

        await self.bus.publish(
            MessageEnvelope(
                correlation_id=envelope.correlation_id,
                sender=self.name,
                recipient="DecisionAgent",
                topic="prediction.ready",
                type="PredictionResult",
                payload={
                    "anomaly": anomaly.model_dump(mode="json"),
                    "prediction": prediction.model_dump(mode="json"),
                },
            )
        )

    def compute_prediction(
        self,
        anomaly: AnomalyEvent,
        telemetry_hist: list[dict[str, Any]],
        rag_sources: list[RagSource],
    ) -> PredictionResult:
        """Compute RUL via linear regression slope and failure risk score."""
        fault = anomaly.suspected_fault
        metric_name, fail_thresh, is_upper = _FAILURE_LIMITS.get(fault, ("temperature", 95.0, True))

        values = [float(row[metric_name]) for row in telemetry_hist if metric_name in row]
        if not values:
            values = [float(anomaly.metrics_snapshot.get(metric_name, 50.0))]

        slope = 0.0
        if len(values) >= 4:
            x = np.arange(len(values), dtype=float)
            y = np.asarray(values, dtype=float)
            slope = float(np.polyfit(x, y, 1)[0])

        current_val = values[-1]
        # Estimate RUL in hours (simulator ticks map to accelerated operational hours)
        if is_upper:
            margin = max(0.1, fail_thresh - current_val)
            rate = max(0.05, slope)
        else:
            margin = max(0.1, current_val - fail_thresh)
            rate = max(0.05, -slope)

        # Convert ticks-to-threshold into realistic operational hours for display & rule evaluation
        raw_hours = (margin / rate) * 0.25
        if anomaly.severity == Severity.CRITICAL:
            rul_hours = round(max(0.4, min(raw_hours, 1.8)), 2)
            risk_score = round(min(0.99, 0.78 + (1.8 - rul_hours) * 0.11), 3)
        elif anomaly.severity == Severity.WARNING:
            rul_hours = round(max(2.2, min(raw_hours, 7.5)), 2)
            risk_score = round(min(0.76, 0.45 + (7.5 - rul_hours) * 0.05), 3)
        else:
            rul_hours = round(max(8.0, min(raw_hours, 24.0)), 2)
            risk_score = round(0.25, 3)

        confidence = round(min(0.96, 0.65 + min(len(values), 25) * 0.012), 2)
        kb_hint = rag_sources[0].source if rag_sources else "standard_sop"

        rec_map = {
            "bearing_wear": "Inspect spindle bearing cartridge, verify lubrication, and throttle feed rate.",
            "overheating": "Verify cooling fan/coolant flow and derate spindle/motor load immediately.",
            "motor_overload": "Check for mechanical binding or brake drag and reduce line torque load.",
            "hydraulic_pressure_drop": "Inspect suction strainer, proportional relief valve, and piston seals.",
            "vision_defect_spike": "Reduce line speed to stabilize tolerances and inspect ring-light/optics.",
            "conveyor_jam": "Halt conveyor drive, dispatch robot to inspect transfer gate, clear obstruction.",
        }
        recommendation = rec_map.get(fault, "Perform targeted diagnostic inspection per maintenance SOP.")

        return PredictionResult(
            incident_id=anomaly.incident_id,
            machine_id=anomaly.machine_id,
            line_id=anomaly.line_id,
            failure_risk_score=risk_score,
            rul_hours=rul_hours,
            failure_mode=fault,
            confidence=confidence,
            trend_slope={metric_name: round(slope, 4)},
            rag_sources=rag_sources,
            maintenance_recommendation=f"{recommendation} (Ref: {kb_hint})",
            summary=(
                f"{fault} predicted with {risk_score:.0%} risk and ~{rul_hours:.1f}h RUL "
                f"(slope {slope:+.3f}/tick on {metric_name})."
            ),
        )
