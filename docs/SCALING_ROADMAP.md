# Scaling Roadmap: Toward a Semi-Autonomous Multi-Agent Factory Ecosystem

FactoryMind is architected to evolve cleanly from a single-plant prototype into a distributed, semi-autonomous industrial ecosystem.

## What Already Exists in This Prototype
1. **Decoupled Pub/Sub Communication (`app/message_bus.py`)**: Agents never call each other directly; they exchange typed `MessageEnvelope`s (`id`, `correlation_id`, `sender`, `recipient`, `topic`, `type`, `payload`, `timestamp`) over `AbstractMessageBus`.
2. **Contextual Memory (`app/memory.py`)**: Short-term per-incident context + SQLite long-term incident history with similarity-based precedent recall (`recall_incidents`).
3. **Tool-Use & Guardrails (`app/tools.py`, `app/rules_engine.py`)**: JSON-schema tool registry + declarative YAML policy enforcement (`LLM proposes, rules constrain`).
4. **Live OpenUSD Twin (`digital_twin/usd_builder.py`)**: Real-time USD stage attributes synced with agent decisions.

## Evolution Roadmap

### Phase 1: Distributed Bus & A2A / MCP Interoperability
- Swap `InProcessAsyncBus` for a **NATS JetStream** or **Kafka** implementation of `AbstractMessageBus`.
- Expose `ToolRegistry` via **Model Context Protocol (MCP)** servers for SAP/Siemens MES, IBM Maximo CMMS, and PLC/OPC-UA gateways.
- Adopt **Agent-to-Agent (A2A)** discovery cards so specialized line agents (e.g., `Line_1_CNC_Specialist`) can negotiate cross-line load balancing when one line stops.

### Phase 2: Multi-Agent Collaboration for Complex Root-Cause Analysis
- Introduce a **RootCauseDebate** pattern: when upstream `CNC_01` vibration correlates with downstream `CAM_02` defect spikes, `MonitoringAgent` and `PredictiveAgent` spawn a shared correlation thread to trace cross-machine propagation before `DecisionAgent` acts.
- Upgrade `IncidentMemory` from SQLite keyword matching to vector-indexed **episodic + procedural memory** (storing operator modifications from `MODIFY` decisions as learned preferences).

### Phase 3: External Knowledge & Enterprise Guardrails
- Connect `KnowledgeBaseRAG` to live **NVIDIA NeMo Retriever** pipelines ingesting OEM PDFs, ERP maintenance schedules, and real-time spare-parts inventory.
- Enforce **NeMo Guardrails** alongside `RulesEngine` for multi-tier human escalation (Line Lead → Plant Manager → Safety Officer based on financial/safety blast radius).

### Phase 4: Closed-Loop Omniverse & Isaac Sim
- Stream live OPC-UA telemetry into Omniverse Nucleus and run Isaac Sim physics simulations to validate robot dispatch paths and line-speed thermal impacts *before* applying actions to physical PLCs.
