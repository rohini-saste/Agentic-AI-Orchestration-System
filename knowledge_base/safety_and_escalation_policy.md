# Factory Safety & Human-in-the-Loop Escalation Policy

## Purpose
This policy governs autonomous AI agent actions across FactoryMind production lines to ensure operator safety, equipment protection, and regulatory compliance.

## Mandatory Human Approval Gates
1. **Emergency / Controlled Line Stop (`stop_line`)**: MUST ALWAYS be approved by a human supervisor before execution. No AI agent may unilaterally halt a production line.
2. **Critical Severity Actions**: Any corrective action triggered by a `CRITICAL` severity incident requires human supervisor sign-off.
3. **High-Cost / High-Downtime Actions**: Any action estimated to cost > $500 USD or cause > 10 minutes of unplanned downtime requires human approval.

## Autonomous Actions Allowed (Pre-Authorized)
- Creating CMMS preventive maintenance work orders (`create_work_order`) for `WARNING` or `INFO` incidents.
- Notifying floor technicians (`notify_technician`).
- Throttling line speed to 60% (`reduce_line_speed`) on `WARNING` severity when RUL < 6 hours or defect spike occurs.

## Audit Requirements
Every incident state transition, agent message, rule evaluation, and human approval decision must be persisted to the immutable audit log with timestamps and correlation IDs.
