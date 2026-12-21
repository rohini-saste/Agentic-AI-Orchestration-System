"""MonitoringAgent: subscribes to 1 Hz telemetry and detects anomalies."""

from __future__ import annotations

from collections import deque
from typing import Any

import numpy as np

from app.agents.base_agent import BaseAgent
from app.schemas import (
    AnomalyEvent,
    MachineStatus,
    MachineType,
    MessageEnvelope,
    Severity,
    TelemetryReading,
)


# Threshold rules per machine type: (metric, operator, warning_val, critical_val)
_THRESHOLD_RULES: dict[MachineType, list[tuple[str, str, float, float]]] = {
    MachineType.CNC_MILL: [
        ("temperature", ">", 75.0, 88.0),
        ("vibration", ">", 4.0, 6.5),
        ("motor_current", ">", 30.0, 36.0),
    ],
    MachineType.ROBOTIC_ARM: [
        ("temperature", ">", 68.0, 80.0),
        ("vibration", ">", 3.2, 5.0),
        ("motor_current", ">", 20.0, 26.0),
    ],
    MachineType.CONVEYOR: [
        ("temperature", ">", 65.0, 78.0),
        ("motor_current", ">", 14.0, 18.0),
        ("rpm", "<", 900.0, 600.0),
        ("throughput", "<", 30.0, 15.0),
    ],
    MachineType.HYDRAULIC_PRESS: [
        ("pressure", "<", 155.0, 130.0),
        ("temperature", ">", 72.0, 85.0),
        ("vibration", ">", 3.8, 5.5),
    ],
    MachineType.VISION_CAMERA: [
        ("defect_rate", ">", 4.5, 8.0),
        ("throughput", "<", 35.0, 20.0),
        ("temperature", ">", 62.0, 75.0),
    ],
}


class MonitoringAgent(BaseAgent):
    """Detects anomalies using rolling z-scores plus domain threshold rules."""

    name = "MonitoringAgent"
    system_prompt = (
        "You are MonitoringAgent in a smart factory. You continuously inspect 1 Hz "
        "machine telemetry using rolling z-scores and engineering thresholds to detect "
        "anomalies early and classify severity (INFO, WARNING, CRITICAL)."
    )

    def __init__(self, *args: Any, cooldown_ticks: int = 12, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._windows: dict[str, deque[TelemetryReading]] = {}
        self._cooldown_ticks = cooldown_ticks
        self._last_alert_tick: dict[str, int] = {}
        self._tick_counter: int = 0

    def register_subscriptions(self) -> None:
        self.bus.subscribe("telemetry.reading", self.handle_telemetry)

    def reset_cooldown(self, machine_id: str) -> None:
        self._last_alert_tick.pop(machine_id, None)

    async def handle_telemetry(self, envelope: MessageEnvelope) -> None:
        """Process incoming telemetry reading and publish anomaly.detected if triggered."""
        t0 = self._now_ms()
        reading = TelemetryReading.model_validate(envelope.payload)
        self._tick_counter += 1

        if reading.status in (MachineStatus.STOPPED, MachineStatus.CRITICAL):
            return

        win = self._windows.setdefault(reading.machine_id, deque(maxlen=30))
        win.append(reading)

        anomaly = self.evaluate_reading(reading, list(win))
        if anomaly is None:
            return

        # Prevent flooding the bus every 1s for the same ongoing fault
        last_tick = self._last_alert_tick.get(reading.machine_id, -999)
        # Allow immediate escalation from WARNING -> CRITICAL, otherwise respect cooldown
        if (self._tick_counter - last_tick) < self._cooldown_ticks:
            return

        self._last_alert_tick[reading.machine_id] = self._tick_counter
        self.status = "ACTIVE"
        latency = self._now_ms() - t0
        self._record_call(latency, tokens=0, mode="OFFLINE")

        await self.emit_activity(
            correlation_id=envelope.correlation_id,
            summary=(
                f"Detected {anomaly.severity.value} anomaly on {anomaly.machine_id} "
                f"({anomaly.suspected_fault}): {'; '.join(anomaly.evidence[:2])}"
            ),
            tools_called=["rolling_zscore", "threshold_rules"],
            latency_ms=latency,
            extra={"incident_id": anomaly.incident_id, "severity": anomaly.severity.value},
        )

        await self.bus.publish(
            MessageEnvelope(
                correlation_id=envelope.correlation_id,
                sender=self.name,
                recipient="PredictiveAgent",
                topic="anomaly.detected",
                type="AnomalyEvent",
                payload=anomaly.model_dump(mode="json"),
            )
        )

    def evaluate_reading(
        self,
        reading: TelemetryReading,
        history: list[TelemetryReading],
    ) -> AnomalyEvent | None:
        """Pure evaluation helper (also used directly in unit tests)."""
        rules = _THRESHOLD_RULES.get(reading.machine_type, [])
        evidence: list[str] = []
        z_scores: dict[str, float] = {}
        highest_severity: Severity | None = None

        # 1. Rolling z-score analysis (if enough baseline samples)
        metrics_to_check = ["temperature", "vibration", "motor_current", "pressure", "rpm", "throughput", "defect_rate"]
        if len(history) >= 8:
            baseline = history[:-1]
            for metric in metrics_to_check:
                vals = np.array([getattr(r, metric) for r in baseline], dtype=float)
                mean = float(np.mean(vals))
                std = float(np.std(vals))
                cur = float(getattr(reading, metric))
                if std > 1e-4:
                    z = (cur - mean) / std
                    z_scores[metric] = round(z, 2)
                    if abs(z) >= 3.5:
                        evidence.append(f"{metric} z-score={z:+.2f} (val={cur})")
                        if highest_severity is None:
                            highest_severity = Severity.INFO

        # 2. Engineering threshold rules
        for metric, op, warn_val, crit_val in rules:
            cur = float(getattr(reading, metric))
            if op == ">":
                if cur >= crit_val:
                    highest_severity = Severity.CRITICAL
                    evidence.append(f"{metric}={cur} >= critical {crit_val}")
                elif cur >= warn_val:
                    if highest_severity != Severity.CRITICAL:
                        highest_severity = Severity.WARNING
                    evidence.append(f"{metric}={cur} >= warning {warn_val}")
            elif op == "<":
                if cur <= crit_val:
                    highest_severity = Severity.CRITICAL
                    evidence.append(f"{metric}={cur} <= critical {crit_val}")
                elif cur <= warn_val:
                    if highest_severity != Severity.CRITICAL:
                        highest_severity = Severity.WARNING
                    evidence.append(f"{metric}={cur} <= warning {warn_val}")

        if highest_severity is None or not evidence:
            return None

        suspected_fault = self._infer_fault_mode(reading)
        return AnomalyEvent(
            machine_id=reading.machine_id,
            line_id=reading.line_id,
            machine_type=reading.machine_type,
            severity=highest_severity,
            suspected_fault=suspected_fault,
            evidence=evidence,
            z_scores=z_scores,
            metrics_snapshot={
                "temperature": reading.temperature,
                "vibration": reading.vibration,
                "motor_current": reading.motor_current,
                "pressure": reading.pressure,
                "rpm": reading.rpm,
                "throughput": reading.throughput,
                "defect_rate": reading.defect_rate,
            },
        )

    @staticmethod
    def _infer_fault_mode(reading: TelemetryReading) -> str:
        if reading.active_fault is not None:
            return reading.active_fault.value
        if reading.machine_type == MachineType.CONVEYOR and reading.throughput < 30.0 and reading.rpm < 900.0:
            return "conveyor_jam"
        if reading.machine_type == MachineType.HYDRAULIC_PRESS and reading.pressure < 155.0:
            return "hydraulic_pressure_drop"
        if reading.machine_type == MachineType.VISION_CAMERA and reading.defect_rate > 4.5:
            return "vision_defect_spike"
        if reading.vibration > 3.5:
            return "bearing_wear"
        if reading.motor_current > 24.0:
            return "motor_overload"
        if reading.temperature > 70.0:
            return "overheating"
        return "sensor_drift"
