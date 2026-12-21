"""Machine definitions, nominal sensor baselines, and 3D layout coordinates."""

from __future__ import annotations

from dataclasses import dataclass, field
from app.schemas import FaultType, MachineStatus, MachineType


@dataclass(frozen=True)
class MachineSpec:
    """Static specification and nominal sensor baselines for a factory machine."""

    machine_id: str
    line_id: str
    machine_type: MachineType
    display_name: str
    position_3d: tuple[float, float, float]
    base_temp: float
    base_vibration: float
    base_current: float
    base_pressure: float
    base_rpm: float
    base_throughput: float
    base_defect_rate: float


@dataclass
class MachineRuntimeState:
    """Mutable runtime state for a simulated machine."""

    spec: MachineSpec
    status: MachineStatus = MachineStatus.HEALTHY
    speed_percent: int = 100
    stopped: bool = False
    active_fault: FaultType | None = None
    fault_ticks: int = 0
    fault_bias: float = 1.0
    # Cumulative drift offsets
    temp_offset: float = 0.0
    vib_offset: float = 0.0
    current_offset: float = 0.0
    pressure_offset: float = 0.0
    rpm_offset: float = 0.0
    throughput_offset: float = 0.0
    defect_offset: float = 0.0
    # Latest agent annotations (mirrored to OpenUSD & 3D twin)
    risk_score: float = 0.0
    rul_hours: float = 120.0
    active_incident_id: str = ""
    recommended_action: str = ""
    history_buffer: list[dict] = field(default_factory=list)


MACHINE_SPECS: list[MachineSpec] = [
    # Line 1 (z = -6.0)
    MachineSpec("CNC_01", "Line_1", MachineType.CNC_MILL, "CNC Mill 01", (-9.0, 0.0, -6.0), 52.0, 1.4, 18.5, 6.2, 11200.0, 52.0, 0.7),
    MachineSpec("ARM_01", "Line_1", MachineType.ROBOTIC_ARM, "Robotic Arm 01", (-3.0, 0.0, -6.0), 46.0, 0.8, 11.2, 6.0, 1800.0, 52.0, 0.5),
    MachineSpec("CONV_01", "Line_1", MachineType.CONVEYOR, "Conveyor 01", (3.0, 0.0, -6.0), 41.0, 0.9, 7.5, 5.8, 1500.0, 52.0, 0.4),
    MachineSpec("PRESS_01", "Line_1", MachineType.HYDRAULIC_PRESS, "Hydraulic Press 01", (9.0, 0.0, -6.0), 49.0, 1.5, 21.0, 200.0, 950.0, 50.0, 0.8),
    # Line 2 (z = 0.0)
    MachineSpec("CNC_02", "Line_2", MachineType.CNC_MILL, "CNC Mill 02", (-9.0, 0.0, 0.0), 53.0, 1.5, 19.0, 6.1, 11000.0, 51.0, 0.8),
    MachineSpec("ARM_02", "Line_2", MachineType.ROBOTIC_ARM, "Robotic Arm 02", (-3.0, 0.0, 0.0), 45.0, 0.9, 11.5, 6.0, 1780.0, 51.0, 0.6),
    MachineSpec("CONV_02", "Line_2", MachineType.CONVEYOR, "Conveyor 02", (3.0, 0.0, 0.0), 42.0, 1.0, 7.8, 5.9, 1480.0, 51.0, 0.5),
    MachineSpec("CAM_02", "Line_2", MachineType.VISION_CAMERA, "Vision Station 02", (9.0, 0.0, 0.0), 39.0, 0.3, 3.2, 5.5, 0.0, 51.0, 0.9),
    # Line 3 (z = +6.0)
    MachineSpec("CNC_03", "Line_3", MachineType.CNC_MILL, "CNC Mill 03", (-9.0, 0.0, 6.0), 51.0, 1.3, 18.0, 6.2, 11300.0, 53.0, 0.6),
    MachineSpec("PRESS_03", "Line_3", MachineType.HYDRAULIC_PRESS, "Hydraulic Press 03", (-3.0, 0.0, 6.0), 48.0, 1.4, 20.5, 202.0, 960.0, 53.0, 0.7),
    MachineSpec("CONV_03", "Line_3", MachineType.CONVEYOR, "Conveyor 03", (3.0, 0.0, 6.0), 40.0, 0.8, 7.4, 5.8, 1510.0, 53.0, 0.4),
    MachineSpec("CAM_03", "Line_3", MachineType.VISION_CAMERA, "Vision Station 03", (9.0, 0.0, 6.0), 38.0, 0.3, 3.1, 5.5, 0.0, 53.0, 0.8),
]
