# FactoryMind Agent Workflow & State Machine

## 6-Step Multi-Agent Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant Sim as FactorySimulator
    participant Bus as AsyncMessageBus
    participant Mon as MonitoringAgent
    participant Pred as PredictiveAgent
    participant Dec as DecisionAgent
    participant Rules as RulesEngine (YAML)
    participant Orch as OrchestrationAgent
    participant Human as Human Supervisor
    participant Ext as MES / CMMS / Robot

    Sim->>Bus: publish(telemetry.reading)
    Bus->>Mon: deliver(TelemetryReading)
    Mon->>Mon: Rolling Z-Score + Thresholds
    Mon->>Bus: publish(anomaly.detected)
    Bus->>Orch: create Incident (DETECTED)
    Bus->>Pred: deliver(AnomalyEvent)
    Pred->>Pred: get_telemetry + query_knowledge_base (RAG) + RUL Regression
    Pred->>Bus: publish(prediction.ready)
    Bus->>Orch: transition (DETECTED -> ANALYZED)
    Bus->>Dec: deliver(PredictionResult)
    Dec->>Dec: recall_incidents (SQLite) + Nemotron/Offline Reasoning
    Dec->>Rules: validate_and_build_actions()
    Dec->>Bus: publish(decision.ready)
    Bus->>Orch: transition (ANALYZED -> DECIDED)

    alt Requires Human Approval (CRITICAL or stop_line)
        Orch->>Orch: transition (DECIDED -> AWAITING_APPROVAL)
        Orch-->>Human: WebSocket Approval Modal
        alt Approved / Modified
            Human->>Bus: publish(incident.approval: APPROVE/MODIFY)
            Bus->>Orch: transition (AWAITING_APPROVAL -> EXECUTING)
            Orch->>Ext: stop_line / create_work_order / dispatch_robot
            Orch->>Orch: transition (EXECUTING -> RESOLVED)
        else Rejected
            Human->>Bus: publish(incident.approval: REJECT)
            Orch->>Orch: transition (AWAITING_APPROVAL -> REJECTED)
        end
    else Pre-Authorized (WARNING / LOW-Risk)
        Orch->>Orch: transition (DECIDED -> EXECUTING)
        Orch->>Ext: set_line_speed / create_work_order
        alt Execution Succeeded
            Orch->>Orch: transition (EXECUTING -> RESOLVED)
        else Execution Error / Timeout
            Orch->>Orch: transition (EXECUTING -> FAILED)
        end
    end
```

## Incident State Machine

```mermaid
stateDiagram-v2
    [*] --> DETECTED : MonitoringAgent
    DETECTED --> ANALYZED : PredictiveAgent
    ANALYZED --> DECIDED : DecisionAgent
    DECIDED --> AWAITING_APPROVAL : Critical / High-Cost Gate
    DECIDED --> EXECUTING : Pre-Authorized (Auto)
    AWAITING_APPROVAL --> EXECUTING : Human APPROVE / MODIFY
    AWAITING_APPROVAL --> REJECTED : Human REJECT
    EXECUTING --> RESOLVED : MES/CMMS Success
    EXECUTING --> FAILED : Execution Error
    DETECTED --> FAILED : Pipeline Error
    ANALYZED --> FAILED : Pipeline Error
    DECIDED --> FAILED : Pipeline Error
```
