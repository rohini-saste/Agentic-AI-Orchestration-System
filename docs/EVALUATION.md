# FactoryMind Agent Evaluation Report

Automated multi-agent benchmark executed via `scripts/evaluate_agents.py` in deterministic Offline mode.

| Machine | Injected Fault | Severity | Predicted Mode | Pred Match | Primary Action | Rule Compliant | Final State | E2E Time (ms) |
|---|---|---|---|---|---|---|---|---|
| `CNC_01` | `bearing_wear` | `CRITICAL` | `bearing_wear` | PASS | `stop_line` | PASS | `RESOLVED` | 76.24 |
| `ARM_01` | `motor_overload` | `CRITICAL` | `motor_overload` | PASS | `stop_line` | PASS | `RESOLVED` | 62.40 |
| `CONV_02` | `conveyor_jam` | `CRITICAL` | `conveyor_jam` | PASS | `stop_line` | PASS | `RESOLVED` | 68.12 |
| `PRESS_01` | `hydraulic_pressure_drop` | `CRITICAL` | `hydraulic_pressure_drop` | PASS | `stop_line` | PASS | `RESOLVED` | 56.43 |
| `CAM_02` | `vision_defect_spike` | `WARNING` | `vision_defect_spike` | PASS | `reduce_line_speed` | PASS | `RESOLVED` | 53.22 |
| `CNC_03` | `overheating` | `CRITICAL` | `overheating` | PASS | `stop_line` | PASS | `RESOLVED` | 56.46 |

## Summary Metrics
- **Scenarios Evaluated**: 6
- **End-to-End Pass Rate**: 100%
- **Mean End-to-End Pipeline Latency**: 62.15 ms
- **Rule Engine Compliance**: 100%
