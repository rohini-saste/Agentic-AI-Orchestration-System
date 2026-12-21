"""Workflow state machine for FactoryMind incident lifecycle."""

from __future__ import annotations

from app.schemas import IncidentRecord, IncidentState, StateTransition, utc_now


VALID_TRANSITIONS: dict[IncidentState, set[IncidentState]] = {
    IncidentState.DETECTED: {IncidentState.ANALYZED, IncidentState.FAILED},
    IncidentState.ANALYZED: {IncidentState.DECIDED, IncidentState.FAILED},
    IncidentState.DECIDED: {
        IncidentState.AWAITING_APPROVAL,
        IncidentState.EXECUTING,
        IncidentState.FAILED,
    },
    IncidentState.AWAITING_APPROVAL: {
        IncidentState.EXECUTING,
        IncidentState.REJECTED,
        IncidentState.FAILED,
    },
    IncidentState.EXECUTING: {IncidentState.RESOLVED, IncidentState.FAILED},
    IncidentState.RESOLVED: set(),
    IncidentState.REJECTED: set(),
    IncidentState.FAILED: set(),
}


class InvalidStateTransitionError(ValueError):
    """Raised when an invalid incident state transition is attempted."""


def transition_incident(
    record: IncidentRecord,
    to_state: IncidentState,
    actor: str,
    reason: str,
) -> StateTransition:
    """Validate and apply a state transition to an IncidentRecord."""
    current = record.state
    allowed = VALID_TRANSITIONS.get(current, set())
    if to_state not in allowed:
        raise InvalidStateTransitionError(
            f"Cannot transition incident {record.incident_id} from {current.value} to {to_state.value}"
        )

    now = utc_now()
    transition = StateTransition(
        from_state=current,
        to_state=to_state,
        actor=actor,
        reason=reason,
        timestamp=now,
    )
    record.state = to_state
    record.updated_at = now
    record.transitions.append(transition)
    return transition
