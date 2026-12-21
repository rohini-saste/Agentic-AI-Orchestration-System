"""Short-term (per-incident) and long-term (SQLite) contextual memory."""

from __future__ import annotations

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any

from app.config import settings
from app.schemas import IncidentRecord, MemoryRecallItem

logger = logging.getLogger("factorymind.memory")


class IncidentMemory:
    """Manages short-term active incident context and long-term SQLite incident history."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path or settings.db_path
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._short_term: dict[str, dict[str, Any]] = {}
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    correlation_id TEXT NOT NULL,
                    machine_id TEXT NOT NULL,
                    line_id TEXT NOT NULL,
                    machine_type TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    failure_mode TEXT NOT NULL,
                    action_taken TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    human_decision TEXT,
                    state TEXT NOT NULL,
                    record_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    incident_id TEXT NOT NULL,
                    from_state TEXT,
                    to_state TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    timestamp TEXT NOT NULL
                )
                """
            )
            conn.commit()
        self._seed_baseline_history_if_empty()

    def _seed_baseline_history_if_empty(self) -> None:
        """Seed 3 realistic historical precedents so memory recall works from first run."""
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
            if count > 0:
                return
            seeds = [
                (
                    "HIST-2025-114",
                    "seed-corr-114",
                    "CNC_01",
                    "Line_1",
                    "cnc_mill",
                    "CRITICAL",
                    "bearing_wear",
                    "reduce_line_speed",
                    "RESOLVED: Spindle bearing replaced during shift change; saved $18,000.",
                    "APPROVE",
                    "RESOLVED",
                    json.dumps({"seeded": True, "incident_id": "HIST-2025-114"}),
                    "2025-11-14T08:15:00+00:00",
                    "2025-11-14T08:40:00+00:00",
                ),
                (
                    "HIST-2026-009",
                    "seed-corr-009",
                    "CONV_02",
                    "Line_2",
                    "conveyor",
                    "CRITICAL",
                    "conveyor_jam",
                    "stop_line",
                    "RESOLVED: Pallet bracket cleared by technician after robot inspection.",
                    "APPROVE",
                    "RESOLVED",
                    json.dumps({"seeded": True, "incident_id": "HIST-2026-009"}),
                    "2026-01-09T14:22:00+00:00",
                    "2026-01-09T14:34:00+00:00",
                ),
                (
                    "HIST-2026-022",
                    "seed-corr-022",
                    "PRESS_03",
                    "Line_3",
                    "hydraulic_press",
                    "WARNING",
                    "hydraulic_pressure_drop",
                    "reduce_line_speed",
                    "RESOLVED: Suction strainer cleaned; pressure stabilized at 200 bar.",
                    "AUTO",
                    "RESOLVED",
                    json.dumps({"seeded": True, "incident_id": "HIST-2026-022"}),
                    "2026-02-22T10:05:00+00:00",
                    "2026-02-22T10:30:00+00:00",
                ),
            ]
            conn.executemany(
                """
                INSERT INTO incidents (
                    incident_id, correlation_id, machine_id, line_id, machine_type,
                    severity, failure_mode, action_taken, outcome, human_decision,
                    state, record_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                seeds,
            )
            conn.commit()

    # --- Short-term memory ---
    def set_short_term(self, incident_id: str, key: str, value: Any) -> None:
        self._short_term.setdefault(incident_id, {})[key] = value

    def get_short_term(self, incident_id: str) -> dict[str, Any]:
        return self._short_term.get(incident_id, {})

    # --- Long-term memory ---
    def save_incident(self, record: IncidentRecord) -> None:
        """Upsert an incident record into SQLite."""
        failure_mode = (
            record.prediction.failure_mode
            if record.prediction
            else record.anomaly.suspected_fault
        )
        action_taken = (
            record.decision.primary_action.action_type.value
            if record.decision
            else "pending"
        )
        outcome = f"State={record.state.value}"
        if record.execution_results:
            outcome = "; ".join(
                str(res.get("message", res.get("status", "executed")))
                for res in record.execution_results
            )

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO incidents (
                    incident_id, correlation_id, machine_id, line_id, machine_type,
                    severity, failure_mode, action_taken, outcome, human_decision,
                    state, record_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(incident_id) DO UPDATE SET
                    severity=excluded.severity,
                    failure_mode=excluded.failure_mode,
                    action_taken=excluded.action_taken,
                    outcome=excluded.outcome,
                    human_decision=excluded.human_decision,
                    state=excluded.state,
                    record_json=excluded.record_json,
                    updated_at=excluded.updated_at
                """,
                (
                    record.incident_id,
                    record.correlation_id,
                    record.machine_id,
                    record.line_id,
                    record.anomaly.machine_type.value,
                    record.severity.value,
                    failure_mode,
                    action_taken,
                    outcome,
                    record.human_decision,
                    record.state.value,
                    record.model_dump_json(),
                    record.created_at.isoformat(),
                    record.updated_at.isoformat(),
                ),
            )
            conn.commit()

    def log_transition(
        self,
        incident_id: str,
        from_state: str | None,
        to_state: str,
        actor: str,
        reason: str,
        timestamp: str,
    ) -> None:
        """Append a state transition to the audit_log table."""
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_log (incident_id, from_state, to_state, actor, reason, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (incident_id, from_state, to_state, actor, reason, timestamp),
            )
            conn.commit()

    def recall_similar(
        self,
        machine_type: str,
        failure_mode: str,
        machine_id: str | None = None,
        exclude_incident_id: str | None = None,
        limit: int = 3,
    ) -> list[MemoryRecallItem]:
        """Recall similar past incidents ranked by failure_mode, machine_type, and machine_id."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT incident_id, machine_id, machine_type, failure_mode, action_taken, outcome
                FROM incidents
                ORDER BY updated_at DESC
                LIMIT 50
                """
            ).fetchall()

        scored: list[MemoryRecallItem] = []
        for row in rows:
            if exclude_incident_id and row["incident_id"] == exclude_incident_id:
                continue
            score = 0.0
            if row["failure_mode"].lower() == failure_mode.lower():
                score += 0.55
            if row["machine_type"].lower() == machine_type.lower():
                score += 0.30
            if machine_id and row["machine_id"].lower() == machine_id.lower():
                score += 0.15
            if score > 0.25:
                scored.append(
                    MemoryRecallItem(
                        incident_id=row["incident_id"],
                        machine_id=row["machine_id"],
                        failure_mode=row["failure_mode"],
                        action_taken=row["action_taken"],
                        outcome=row["outcome"],
                        similarity=round(min(score, 1.0), 2),
                    )
                )

        scored.sort(key=lambda x: x.similarity, reverse=True)
        return scored[:limit]

    def list_incidents(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return recent incident summaries for the dashboard."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT incident_id, machine_id, line_id, machine_type, severity,
                       failure_mode, action_taken, outcome, human_decision, state,
                       created_at, updated_at
                FROM incidents
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def export_audit_trail(self) -> list[dict[str, Any]]:
        """Export full audit log for compliance/download."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, incident_id, from_state, to_state, actor, reason, timestamp
                FROM audit_log
                ORDER BY id DESC
                """
            ).fetchall()
        return [dict(r) for r in rows]
