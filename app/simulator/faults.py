"""Fault progression models for injected industrial failure scenarios."""

from __future__ import annotations

from app.schemas import FaultType
from app.simulator.machines import MachineRuntimeState


def apply_fault_progression(state: MachineRuntimeState) -> None:
    """Advance active fault degradation curves by one simulation tick (~1s)."""
    fault = state.active_fault
    if fault is None or state.stopped:
        return

    state.fault_ticks += 1
    bias = state.fault_bias
    speed_factor = max(0.3, state.speed_percent / 100.0)

    if fault == FaultType.BEARING_WEAR:
        # Progressive vibration surge + secondary thermal rise
        state.vib_offset = min(8.2, state.vib_offset + 0.85 * bias * speed_factor)
        state.temp_offset = min(34.0, state.temp_offset + 2.4 * bias * speed_factor)
        state.current_offset = min(9.0, state.current_offset + 0.6 * bias)

    elif fault == FaultType.OVERHEATING:
        # Rapid thermal runaway
        state.temp_offset = min(44.0, state.temp_offset + 4.2 * bias * speed_factor)
        state.current_offset = min(8.0, state.current_offset + 0.7 * bias)
        state.vib_offset = min(2.2, state.vib_offset + 0.2 * bias)

    elif fault == FaultType.MOTOR_OVERLOAD:
        # High current draw + torque drag + heat
        state.current_offset = min(21.0, state.current_offset + 3.2 * bias * speed_factor)
        state.temp_offset = min(32.0, state.temp_offset + 2.5 * bias * speed_factor)
        state.rpm_offset = max(-3200.0, state.rpm_offset - 280.0 * bias)

    elif fault == FaultType.HYDRAULIC_PRESSURE_DROP:
        # Pressure loss + pump cavitation vibration
        state.pressure_offset = max(-95.0, state.pressure_offset - 12.5 * bias)
        state.vib_offset = min(4.8, state.vib_offset + 0.55 * bias)
        state.temp_offset = min(18.0, state.temp_offset + 1.2 * bias)

    elif fault == FaultType.VISION_DEFECT_SPIKE:
        # Defect rate surge + slight throughput dip
        state.defect_offset = min(11.5, state.defect_offset + 1.6 * bias)
        state.throughput_offset = max(-18.0, state.throughput_offset - 2.0 * bias)

    elif fault == FaultType.CONVEYOR_JAM:
        # Immediate throughput collapse, RPM drop, current spike
        state.throughput_offset = max(-48.0, state.throughput_offset - 14.0 * bias)
        state.rpm_offset = max(-1250.0, state.rpm_offset - 360.0 * bias)
        state.current_offset = min(14.0, state.current_offset + 3.5 * bias)
        state.vib_offset = min(3.5, state.vib_offset + 0.6 * bias)
