"""Smart factory telemetry simulator (3 lines x 4 machines at ~1 Hz)."""

from __future__ import annotations

import logging
import random
from collections import deque
from typing import Any

from app.schemas import FaultType, MachineStatus, TelemetryReading
from app.simulator.faults import apply_fault_progression
from app.simulator.machines import MACHINE_SPECS, MachineRuntimeState

logger = logging.getLogger("factorymind.simulator")


class FactorySimulator:
    """Simulates 12 machines across 3 production lines with noise, drift, and faults."""

    def __init__(self, history_len: int = 120) -> None:
        self._rng = random.Random(42)
        self._history_len = history_len
        self.machines: dict[str, MachineRuntimeState] = {
            spec.machine_id: MachineRuntimeState(spec=spec) for spec in MACHINE_SPECS
        }
        self._telemetry_history: dict[str, deque[TelemetryReading]] = {
            spec.machine_id: deque(maxlen=history_len) for spec in MACHINE_SPECS
        }
        self.random_incidents_enabled: bool = False
        self.tick_count: int = 0
        self.robot_state: dict[str, Any] = {
            "robot_id": "FM-BOT-01",
            "status": "IDLE",
            "target_machine_id": None,
            "position": [0.0, 0.0, 11.0],
            "task": "Charging at dock",
        }

    def step(self) -> list[TelemetryReading]:
        """Advance all 12 machines by 1 tick (~1s) and return TelemetryReading list."""
        self.tick_count += 1

        # Optional random incidents mode
        if self.random_incidents_enabled and self.tick_count % 30 == 0:
            self._maybe_inject_random_fault()

        readings: list[TelemetryReading] = []
        for machine_id, state in self.machines.items():
            apply_fault_progression(state)
            reading = self._sample_reading(state)
            self._telemetry_history[machine_id].append(reading)
            readings.append(reading)

        return readings

    def _maybe_inject_random_fault(self) -> None:
        healthy = [
            m for m in self.machines.values()
            if m.active_fault is None and not m.stopped and m.status == MachineStatus.HEALTHY
        ]
        if not healthy:
            return
        target = self._rng.choice(healthy)
        fault_map = {
            "cnc_mill": [FaultType.BEARING_WEAR, FaultType.OVERHEATING, FaultType.MOTOR_OVERLOAD],
            "robotic_arm": [FaultType.MOTOR_OVERLOAD, FaultType.OVERHEATING],
            "conveyor": [FaultType.CONVEYOR_JAM, FaultType.MOTOR_OVERLOAD],
            "hydraulic_press": [FaultType.HYDRAULIC_PRESSURE_DROP, FaultType.OVERHEATING],
            "vision_camera": [FaultType.VISION_DEFECT_SPIKE],
        }
        choices = fault_map.get(target.spec.machine_type.value, [FaultType.OVERHEATING])
        self.inject_fault(target.spec.machine_id, self._rng.choice(choices), severity_bias=1.0)

    def _sample_reading(self, state: MachineRuntimeState) -> TelemetryReading:
        spec = state.spec
        if state.stopped:
            # Gradual cooling when stopped
            state.temp_offset = max(0.0, state.temp_offset - 1.5)
            state.vib_offset = 0.0
            state.current_offset = 0.0
            return TelemetryReading(
                machine_id=spec.machine_id,
                line_id=spec.line_id,
                machine_type=spec.machine_type,
                temperature=round(max(24.0, spec.base_temp - 12.0 + state.temp_offset + self._rng.gauss(0, 0.2)), 2),
                vibration=0.05,
                motor_current=0.2,
                pressure=round(spec.base_pressure * 0.4, 2),
                rpm=0.0,
                throughput=0.0,
                defect_rate=0.0,
                speed_percent=0,
                status=MachineStatus.STOPPED,
                active_fault=state.active_fault,
            )

        speed_scale = state.speed_percent / 100.0
        temp = spec.base_temp * (0.85 + 0.15 * speed_scale) + state.temp_offset + self._rng.gauss(0, 0.45)
        vib = max(0.1, spec.base_vibration * speed_scale + state.vib_offset + self._rng.gauss(0, 0.08))
        curr = max(0.5, spec.base_current * (0.7 + 0.3 * speed_scale) + state.current_offset + self._rng.gauss(0, 0.3))
        press = max(0.5, spec.base_pressure + state.pressure_offset + self._rng.gauss(0, 0.6))
        rpm = max(0.0, spec.base_rpm * speed_scale + state.rpm_offset + self._rng.gauss(0, 25.0)) if spec.base_rpm > 0 else 0.0
        tput = max(0.0, spec.base_throughput * speed_scale + state.throughput_offset + self._rng.gauss(0, 0.8))
        defect = max(0.05, spec.base_defect_rate + state.defect_offset + self._rng.gauss(0, 0.12))

        return TelemetryReading(
            machine_id=spec.machine_id,
            line_id=spec.line_id,
            machine_type=spec.machine_type,
            temperature=round(temp, 2),
            vibration=round(vib, 2),
            motor_current=round(curr, 2),
            pressure=round(press, 2),
            rpm=round(rpm, 1),
            throughput=round(tput, 1),
            defect_rate=round(defect, 2),
            speed_percent=state.speed_percent,
            status=state.status,
            active_fault=state.active_fault,
        )

    def inject_fault(
        self,
        machine_id: str,
        fault_type: FaultType,
        severity_bias: float = 1.0,
    ) -> MachineRuntimeState:
        """Inject a fault scenario into a specific machine."""
        if machine_id not in self.machines:
            raise KeyError(f"Unknown machine_id: {machine_id}")
        state = self.machines[machine_id]
        state.stopped = False
        state.active_fault = fault_type
        state.fault_ticks = 0
        state.fault_bias = severity_bias
        logger.warning("Injected fault %s (bias=%.2f) on %s", fault_type.value, severity_bias, machine_id)
        return state

    def clear_fault(self, machine_id: str) -> None:
        """Restore a machine to healthy baseline."""
        state = self.machines.get(machine_id)
        if not state:
            return
        state.active_fault = None
        state.fault_ticks = 0
        state.stopped = False
        state.speed_percent = 100
        state.status = MachineStatus.HEALTHY
        state.temp_offset = 0.0
        state.vib_offset = 0.0
        state.current_offset = 0.0
        state.pressure_offset = 0.0
        state.rpm_offset = 0.0
        state.throughput_offset = 0.0
        state.defect_offset = 0.0
        state.risk_score = 0.0
        state.rul_hours = 120.0
        state.active_incident_id = ""
        state.recommended_action = ""

    def set_line_speed(self, line_id: str, speed_percent: int) -> list[str]:
        """Set speed_percent (30..100) for all machines on a production line."""
        affected: list[str] = []
        clamped = max(30, min(100, speed_percent))
        for m_id, state in self.machines.items():
            if state.spec.line_id == line_id:
                state.stopped = False
                state.speed_percent = clamped
                affected.append(m_id)
        return affected

    def stop_line(self, line_id: str) -> list[str]:
        """Stop all machines on a production line."""
        affected: list[str] = []
        for m_id, state in self.machines.items():
            if state.spec.line_id == line_id:
                state.stopped = True
                state.speed_percent = 0
                state.status = MachineStatus.STOPPED
                affected.append(m_id)
        return affected

    def resume_line(self, line_id: str) -> list[str]:
        """Resume all machines on a production line and clear active faults."""
        affected: list[str] = []
        for m_id, state in self.machines.items():
            if state.spec.line_id == line_id:
                self.clear_fault(m_id)
                affected.append(m_id)
        return affected

    def get_history(self, machine_id: str, limit: int = 60) -> list[TelemetryReading]:
        """Return recent TelemetryReading objects for a machine."""
        buf = self._telemetry_history.get(machine_id)
        if not buf:
            return []
        return list(buf)[-limit:]

    def get_snapshot(self) -> dict[str, Any]:
        """Return full factory snapshot for API & WebSocket clients."""
        machines_data = []
        for m_id, state in self.machines.items():
            latest = self._telemetry_history[m_id][-1] if self._telemetry_history[m_id] else self._sample_reading(state)
            machines_data.append({
                "machine_id": m_id,
                "line_id": state.spec.line_id,
                "machine_type": state.spec.machine_type.value,
                "display_name": state.spec.display_name,
                "position_3d": list(state.spec.position_3d),
                "status": state.status.value,
                "speed_percent": state.speed_percent,
                "active_fault": state.active_fault.value if state.active_fault else None,
                "risk_score": round(state.risk_score, 3),
                "rul_hours": round(state.rul_hours, 2),
                "active_incident_id": state.active_incident_id,
                "recommended_action": state.recommended_action,
                "telemetry": latest.model_dump(mode="json"),
            })
        return {
            "tick": self.tick_count,
            "random_incidents_enabled": self.random_incidents_enabled,
            "robot": self.robot_state,
            "machines": machines_data,
        }
