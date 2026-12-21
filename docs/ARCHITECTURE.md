# FactoryMind Architecture

## System Architecture Diagram

```mermaid
flowchart TB
    subgraph Sim["Physical / Digital Twin Layer"]
        SIM["Factory Simulator (3 Lines x 4 Machines @ 1 Hz)"]
        USD["OpenUSD Generator (digital_twin/factory.usda)"]
        OV["NVIDIA Omniverse / Isaac Sim (omniverse_live_sync.py)"]
        THREE["Browser 3D Twin (Three.js + OrbitControls)"]
    end

    subgraph Bus["Async Event-Driven Message Bus (AbstractMessageBus)"]
        INPROC["InProcessAsyncBus (asyncio Queue + Wildcard Pub/Sub)"]
    end

    subgraph Agents["Autonomous Multi-Agent Layer"]
        MON["MonitoringAgent (Z-Score + Thresholds)"]
        PRED["PredictiveAgent (Linear RUL + RAG)"]
        DEC["DecisionAgent (Nemotron + RulesEngine)"]
        ORCH["OrchestrationAgent (State Machine + HITL Gate)"]
    end

    subgraph Shared["Shared Services"]
        MEM["IncidentMemory (Short-term + SQLite)"]
        RAG["KnowledgeBaseRAG (Numpy Cosine Index)"]
        TOOLS["ToolRegistry (8 JSON-Schema Tools)"]
        RULES["RulesEngine (config/business_rules.yaml)"]
    end

    subgraph AI["Dual-Mode AI Layer (llm_client.py)"]
        NIM["NVIDIA NIM (Nemotron Super 49B + nv-embedqa-e5-v5)"]
        OFF["Offline Fallback (Deterministic Reasoner + TF-IDF)"]
    end

    subgraph Enterprise["Connected Systems & Human Gate"]
        MES["Mock MES (set_line_speed, stop_line)"]
        CMMS["Mock CMMS (work orders, FM-BOT-01 dispatch)"]
        HUMAN["Human Supervisor (Approve / Reject / Modify)"]
    end

    SIM -->|telemetry.reading| INPROC
    INPROC <--> MON
    INPROC <--> PRED
    INPROC <--> DEC
    INPROC <--> ORCH

    PRED --> TOOLS
    DEC --> TOOLS
    ORCH --> TOOLS
    TOOLS --> MEM
    TOOLS --> RAG
    TOOLS --> MES
    TOOLS --> CMMS
    DEC --> RULES
    DEC --> NIM
    DEC --> OFF
    ORCH -->|AWAITING_APPROVAL| HUMAN
    HUMAN -->|incident.approval| INPROC
    ORCH --> USD
    USD --> OV
    INPROC -->|WebSocket /ws| THREE
```

## Key Design Decisions

1. **Zero Direct Agent-to-Agent Coupling**: All four agents inherit from `BaseAgent` and communicate exclusively via typed `MessageEnvelope` events on `AbstractMessageBus`.
2. **Swappable Message Bus (`app/message_bus.py`)**: `AbstractMessageBus` defines `publish()`, `subscribe()`, `start()`, and `stop()`. The default `InProcessAsyncBus` can be replaced with a NATS JetStream or Apache Kafka adapter without modifying any agent code.
3. **LLM Proposes, Rules Constrain (`app/rules_engine.py`)**: `DecisionAgent` uses NVIDIA Nemotron (or deterministic fallback) for reasoning and explanation, but every proposed action is validated and constrained against `config/business_rules.yaml` before execution.
4. **Dual-Mode Resilience (`app/llm_client.py`)**: If `NVIDIA_API_KEY` is absent or any NIM endpoint fails/times out, the system degrades gracefully to deterministic offline reasoning and local TF-IDF retrieval.
5. **Two-Layer OpenUSD Digital Twin**: `digital_twin/usd_builder.py` continuously writes a valid `factory.usda` stage with custom `factory:*` attributes, while Three.js renders the identical scene graph in the browser with zero GPU or build step.
