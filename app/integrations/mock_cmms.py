"""Simulated Computerized Maintenance Management System (CMMS) REST client."""

from __future__ import annotations

import logging
from typing import Any
from uuid import uuid4

from app.schemas import utc_now
from app.simulator.factory import FactorySimulator

logger = logging.getLogger("factorymind.cmms")


class MockCMMSClient:
    """Simulates CMMS work orders, technician alerts, and mobile robot dispatch."""

    def __init__(self, simulator: FactorySimulator) -> None:
        self.simulator = simulator
        self.work_orders: list[dict[str, Any]] = []
        self.notifications: list[dict[str, Any]] = []

    async def create_work_order(
        self,
        machine_id: str,
        line_id: str,
        priority: str,
        summary: str,
        incident_id: str = "",
    ) -> dict[str, Any]:
        """Create a maintenance work order in CMMS."""
        wo_id = f"WO-{str(uuid4())[:6].upper()}"
        wo = {
            "system": "CMMS",
            "action": "create_work_order",
            "work_order_id": wo_id,
            "incident_id": incident_id,
            "machine_id": machine_id,
            "line_id": line_id,
            "priority": priority,
            "summary": summary,
            "status": "OPEN",
            "message": f"CMMS work order {wo_id} created for {machine_id} ({priority})",
            "timestamp": utc_now().isoformat(),
        }
        self.work_orders.append(wo)
        logger.info(wo["message"])
        return wo

    async def dispatch_robot(
        self,
        machine_id: str,
        task: str = "Thermal & acoustic diagnostic scan",
    ) -> dict[str, Any]:
        """Dispatch autonomous mobile robot FM-BOT-01 to the target machine."""
        machine = self.simulator.machines.get(machine_id)
        target_pos = list(machine.spec.position_3d) if machine else [0.0, 0.0, 0.0]
        # Offset slightly in front of the machine
        robot_target = [target_pos[0], 0.0, target_pos[2] + 1.8]
        self.simulator.robot_state = {
            "robot_id": "FM-BOT-01",
            "status": "DISPATCHED",
            "target_machine_id": machine_id,
            "position": robot_target,
            "task": task,
        }
        res = {
            "system": "CMMS_ROBOTICS",
            "action": "dispatch_robot",
            "robot_id": "FM-BOT-01",
            "machine_id": machine_id,
            "target_position": robot_target,
            "task": task,
            "status": "DISPATCHED",
            "message": f"Robot FM-BOT-01 dispatched to {machine_id} for {task}",
            "timestamp": utc_now().isoformat(),
        }
        logger.info(res["message"])
        return res

    async def notify_technician(
        self,
        machine_id: str,
        severity: str,
        message: str,
    ) -> dict[str, Any]:
        """Send alert notification to on-duty floor technician."""
        note = {
            "system": "CMMS_ALERT",
            "action": "notify_technician",
            "machine_id": machine_id,
            "severity": severity,
            "alert_message": message,
            "status": "SENT",
            "message": f"Technician notified for {machine_id} [{severity}]",
            "timestamp": utc_now().isoformat(),
        }
        self.notifications.append(note)
        logger.info(note["message"])
        return note
