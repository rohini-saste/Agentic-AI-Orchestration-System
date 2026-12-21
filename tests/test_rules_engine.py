"""Tests for YAML RulesEngine constraints and guardrails."""

from app.rules_engine import RulesEngine
from app.schemas import ActionType, Severity


def test_critical_imminent_rul_forces_stop_line_and_approval() -> None:
    engine = RulesEngine()
    actions = engine.validate_and_build_actions(
        severity=Severity.CRITICAL,
        rul_hours=1.1,
        failure_mode="bearing_wear",
        machine_id="CNC_01",
        line_id="Line_1",
        # Even if LLM proposes a weaker action, rules must constrain it:
        llm_proposed_action=ActionType.NOTIFY_TECHNICIAN,
        llm_rationale="Proposing notification.",
    )
    assert actions[0].action_type == ActionType.STOP_LINE
    assert actions[0].requires_human_approval is True
    assert actions[0].rule_id == "RULE_CRIT_IMMINENT_FAILURE"


def test_warning_standard_auto_approves_work_order() -> None:
    engine = RulesEngine()
    actions = engine.validate_and_build_actions(
        severity=Severity.WARNING,
        rul_hours=10.0,
        failure_mode="overheating",
        machine_id="ARM_01",
        line_id="Line_1",
    )
    assert actions[0].action_type == ActionType.CREATE_WORK_ORDER
    assert actions[0].requires_human_approval is False
