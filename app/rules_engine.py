"""Declarative business rules engine loaded from config/business_rules.yaml.

LLM proposes corrective actions; this engine validates, ranks, and enforces
safety guardrails and human-approval gates before any execution.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from app.config import settings
from app.schemas import ActionType, ProposedAction, Severity


_ACTION_COST_MAP: dict[ActionType, tuple[float, float]] = {
    # (estimated_downtime_min, estimated_cost_usd)
    ActionType.STOP_LINE: (25.0, 2400.0),
    ActionType.REDUCE_LINE_SPEED: (5.0, 320.0),
    ActionType.CREATE_WORK_ORDER: (0.0, 150.0),
    ActionType.DISPATCH_ROBOT: (0.0, 40.0),
    ActionType.NOTIFY_TECHNICIAN: (0.0, 0.0),
}


class RulesEngine:
    """Evaluates YAML business rules and constrains LLM-proposed actions."""

    def __init__(self, rules_path: str | None = None) -> None:
        self.rules_path = Path(rules_path or settings.business_rules_path)
        self.guardrails: dict[str, Any] = {}
        self.rules: list[dict[str, Any]] = []
        self.reload()

    def reload(self) -> None:
        """Load and sort rules by descending priority."""
        raw = yaml.safe_load(self.rules_path.read_text(encoding="utf-8"))
        self.guardrails = raw.get("guardrails", {})
        self.rules = sorted(raw.get("rules", []), key=lambda r: r.get("priority", 0), reverse=True)

    def match_rule(self, severity: Severity, rul_hours: float, failure_mode: str) -> dict[str, Any]:
        """Return the highest-priority rule matching the incident attributes."""
        for rule in self.rules:
            cond = rule.get("conditions", {})
            if cond.get("severity") and cond["severity"] != severity.value:
                continue
            if "max_rul_hours" in cond and rul_hours >= float(cond["max_rul_hours"]):
                continue
            if "failure_mode" in cond and cond["failure_mode"] != failure_mode:
                continue
            if "failure_modes" in cond and failure_mode not in cond["failure_modes"]:
                continue
            return rule
        return self.rules[-1]

    def validate_and_build_actions(
        self,
        severity: Severity,
        rul_hours: float,
        failure_mode: str,
        machine_id: str,
        line_id: str,
        llm_proposed_action: ActionType | None = None,
        llm_rationale: str = "",
    ) -> list[ProposedAction]:
        """Validate LLM proposal against YAML rules and return ranked ProposedAction list."""
        rule = self.match_rule(severity, rul_hours, failure_mode)
        required_primary = ActionType(rule["required_action"])
        secondary_list = [ActionType(a) for a in rule.get("secondary_actions", [])]

        # Enforce: if LLM proposed something weaker than a CRITICAL rule requires, override it.
        ordered_types: list[ActionType] = [required_primary]
        if llm_proposed_action and llm_proposed_action != required_primary:
            if severity != Severity.CRITICAL and llm_proposed_action in secondary_list:
                ordered_types = [llm_proposed_action, required_primary]
            elif llm_proposed_action not in ordered_types:
                ordered_types.append(llm_proposed_action)

        for sec in secondary_list:
            if sec not in ordered_types:
                ordered_types.append(sec)

        always_approve = set(self.guardrails.get("always_require_approval_actions", ["stop_line"]))
        crit_requires = bool(self.guardrails.get("critical_requires_approval", True))
        max_cost = float(self.guardrails.get("max_auto_approve_cost_usd", 500.0))
        max_dt = float(self.guardrails.get("max_auto_approve_downtime_minutes", 10.0))
        reduced_speed = int(self.guardrails.get("default_reduced_speed_percent", 60))

        actions: list[ProposedAction] = []
        rule_rationale = rule.get("rationale_template", "").format(
            rul_hours=rul_hours,
            failure_mode=failure_mode,
        )
        combined_rationale = f"{llm_rationale.strip()} [Rule {rule['id']}: {rule_rationale}]".strip()

        for idx, act_type in enumerate(ordered_types):
            downtime, cost = _ACTION_COST_MAP.get(act_type, (0.0, 0.0))
            requires_approval = (
                bool(rule.get("requires_human_approval", False))
                or act_type.value in always_approve
                or (severity == Severity.CRITICAL and crit_requires)
                or cost > max_cost
                or downtime > max_dt
            )
            params: dict[str, Any] = {}
            if act_type == ActionType.REDUCE_LINE_SPEED:
                params["speed_percent"] = reduced_speed
            elif act_type == ActionType.CREATE_WORK_ORDER:
                params["priority"] = "URGENT" if severity == Severity.CRITICAL else "HIGH"
                params["summary"] = f"{failure_mode} on {machine_id} (RUL {rul_hours:.1f}h)"
            elif act_type == ActionType.DISPATCH_ROBOT:
                params["task"] = f"Inspect {machine_id} for {failure_mode}"
            elif act_type == ActionType.NOTIFY_TECHNICIAN:
                params["severity"] = severity.value
                params["message"] = f"{severity.value}: {failure_mode} on {machine_id}"

            actions.append(
                ProposedAction(
                    action_type=act_type,
                    target_machine_id=machine_id,
                    target_line_id=line_id,
                    parameters=params,
                    rationale=combined_rationale if idx == 0 else f"Secondary containment via {act_type.value} ({rule['id']})",
                    estimated_downtime_min=downtime,
                    estimated_cost_usd=cost,
                    risk_level=rule.get("risk_level", "MEDIUM"),
                    requires_human_approval=requires_approval,
                    rule_id=rule["id"],
                )
            )

        return actions
