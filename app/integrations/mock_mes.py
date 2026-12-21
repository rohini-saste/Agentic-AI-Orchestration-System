"""Simulated Manufacturing Execution System (MES) REST client."""

from __future__ import annotations

import logging
from typing import Any

from app.schemas import utc_now
from app.simulator.factory import FactorySimulator

logger = logging.getLogger("factorymind.mes")


class MockMESClient:
    """Simulates MES line control endpoints."""

    def __init__(self, simulator: FactorySimulator) -> None:
        self.simulator = simulator
        self.command_log: list[dict[str, Any]] = []

    async def set_line_speed(self, line_id: str, speed_percent: int, reason: str = "") -> dict[str, Any]:
        """Throttle or restore production line speed."""
        affected = self.simulator.set_line_speed(line_id, speed_percent)
        entry = {
            "system": "MES",
            "action": "set_line_speed",
            "line_id": line_id,
            "speed_percent": speed_percent,
            "affected_machines": affected,
            "reason": reason,
            "status": "SUCCESS",
            "message": f"MES set {line_id} speed to {speed_percent}% ({len(affected)} machines)",
            "timestamp": utc_now().isoformat(),
        }
        self.command_log.append(entry)
        logger.info(entry["message"])
        return entry

    async def stop_line(self, line_id: str, reason: str = "") -> dict[str, Any]:
        """Execute controlled production line stop."""
        affected = self.simulator.stop_line(line_id)
        entry = {
            "system": "MES",
            "action": "stop_line",
            "line_id": line_id,
            "affected_machines": affected,
            "reason": reason,
            "status": "SUCCESS",
            "message": f"MES stopped {line_id} ({len(affected)} machines halted)",
            "timestamp": utc_now().isoformat(),
        }
        self.command_log.append(entry)
        logger.warning(entry["message"])
        return entry

    async def resume_line(self, line_id: str) -> dict[str, Any]:
        """Resume a stopped production line after maintenance."""
        affected = self.simulator.resume_line(line_id)
        entry = {
            "system": "MES",
            "action": "resume_line",
            "line_id": line_id,
            "affected_machines": affected,
            "status": "SUCCESS",
            "message": f"MES resumed {line_id} at 100% speed",
            "timestamp": utc_now().isoformat(),
        }
        self.command_log.append(entry)
        return entry
