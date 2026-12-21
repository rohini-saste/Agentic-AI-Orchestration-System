# FactoryMind — Agentic AI Smart Factory & Digital Twin

**An event-driven multi-agent orchestration system that monitors, predicts, decides, and acts on smart-factory anomalies with human-in-the-loop safety gates, NVIDIA NIM/Nemotron reasoning, and a live OpenUSD + Three.js 3D digital twin.**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-Async%20%2B%20WebSockets-009688)
![NVIDIA NIM](https://img.shields.io/badge/NVIDIA-NIM%20%7C%20Nemotron%20%7C%20OpenUSD-76b900)
![Tests](https://img.shields.io/badge/Pytest-7%2F7%20Passing-2ea44f)
![License](https://img.shields.io/badge/License-MIT-blue)

<p align="center">
  <img src="docs/screenshots/approval_modal.png" alt="FactoryMind Human-in-the-Loop Approval Gate" width="520" />
</p>

## Demo & Visuals

- **Demo Video (2–3 min)**: `<<FILL: Demo video URL (YouTube / Loom / Drive)>>` (recorded using [docs/DEMO_VIDEO_SCRIPT.md](docs/DEMO_VIDEO_SCRIPT.md) and `scripts/demo_scenario.py`)
- **Dashboard Screenshots**:
  - Human-in-the-Loop Approval Gate: [docs/screenshots/approval_modal.png](docs/screenshots/approval_modal.png)
  - 3D Digital Twin (Healthy Baseline): `<<FILL: Capture and save to docs/screenshots/dashboard_normal.png>>`
  - 3D Digital Twin (Fault & Pulsing Beacon): `<<FILL: Capture and save to docs/screenshots/dashboard_fault.png>>`
  - Live Agent Activity Feed & Bus Flow: `<<FILL: Capture and save to docs/screenshots/agent_feed.png>>`

---

## Table of Contents

- [Problem and Solution](#problem-and-solution)
- [Assignment Deliverables Checklist](#assignment-deliverables-checklist)
- [Quickstart](#quickstart)
- [Architecture](#architecture)
- [Workflow](#workflow)
- [The Four Agents](#the-four-agents)
- [NVIDIA Technology Mapping](#nvidia-technology-mapping)
- [Digital Twin (Omniverse / OpenUSD)](#digital-twin-omniverse--openusd)
- [Memory, RAG, and Guardrails](#memory-rag-and-guardrails)
- [Optional Challenge: Semi-Autonomous Ecosystem](#optional-challenge-semi-autonomous-ecosystem)
- [API Reference](#api-reference)
- [Configuration](#configuration)
- [Testing and Evaluation](#testing-and-evaluation)
- [Project Structure](#project-structure)
- [Troubleshooting / FAQ](#troubleshooting--faq)
- [Limitations and Roadmap](#limitations-and-roadmap)
- [Author, License, and Acknowledgements](#author-license-and-acknowledgements)

---

## Problem and Solution

Modern manufacturing floors generate continuous high-frequency telemetry across CNC mills, robotic arms, conveyors, hydraulic presses, and optical inspection stations. Traditional threshold-only alarms flood operators with raw alerts without root-cause context, remaining useful life (RUL) estimates, or safe remediation plans—leading to either unplanned catastrophic downtime or unnecessary line halts.

**FactoryMind** solves this with a decoupled multi-agent architecture where four specialized agents—**Monitoring**, **Predictive**, **Decision**, and **Orchestration**—collaborate over an asynchronous pub/sub message bus. Separating perception, forecasting, policy-constrained reasoning, and execution allows each stage to use the right tool (z-scores, linear regression, RAG, NVIDIA Nemotron, and YAML safety rules) while enforcing a human approval gate before high-impact actions execute on the 3D digital twin.

---

## Assignment Deliverables Checklist

| # | Required Deliverable | Artifact / Location | Status |
|---|---|---|---|
| 1 | Architecture Diagram | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) & [docs/architecture.svg](docs/architecture.svg) | Done |
| 2 | Workflow Diagram | [docs/WORKFLOW.md](docs/WORKFLOW.md) (6-step sequence + state machine) | Done |
| 3 | Technology Mapping | [docs/NVIDIA_TECH_MAPPING.md](docs/NVIDIA_TECH_MAPPING.md) | Done |
| 4 | Working Prototype (2+ collaborating agents) | 4 autonomous agents in [app/agents/](app/agents/orchestrator.py) + [app/main.py](app/main.py) | Done |
| 5 | Short Demonstration Video (2–3 min) | Script in [docs/DEMO_VIDEO_SCRIPT.md](docs/DEMO_VIDEO_SCRIPT.md), driver in [scripts/demo_scenario.py](scripts/demo_scenario.py) | `<<FILL: video URL>>` |
| 6 | GitHub Repository & Instructions | This `README.md`, [CONTRIBUTING.md](CONTRIBUTING.md), [requirements.txt](requirements.txt) | Done |

### Evaluation Criteria Mapping

| Criterion | Weight | Where Demonstrated |
|---|---|---|
| Understanding of Agentic AI architecture | 20% | Typed envelopes, tool registry ([app/tools.py](app/tools.py)), memory ([app/memory.py](app/memory.py)), RAG ([app/rag.py](app/rag.py)) |
| Multi-agent orchestration & collaboration | 20% | `AbstractMessageBus` ([app/message_bus.py](app/message_bus.py)) + 4-agent pipeline & state machine ([app/workflow.py](app/workflow.py)) |
| Understanding of NVIDIA infrastructure | 15% | Dual-mode NIM/Nemotron/Embeddings client ([app/llm_client.py](app/llm_client.py)) & [docs/NVIDIA_TECH_MAPPING.md](docs/NVIDIA_TECH_MAPPING.md) |
| Omniverse / Digital Twin integration | 15% | Live `factory.usda` generator ([digital_twin/usd_builder.py](digital_twin/usd_builder.py)), [omniverse_live_sync.py](digital_twin/omniverse_live_sync.py), Three.js twin ([app/static/twin3d.js](app/static/twin3d.js)) |
| Problem-solving & logical reasoning | 15% | Rolling z-score + RUL trend extrapolation + `RulesEngine` guardrails ([app/rules_engine.py](app/rules_engine.py)) |
| Prototype functionality & code quality | 10% | Typed Pydantic v2 schemas ([app/schemas.py](app/schemas.py)), 7/7 pytest tests, 6/6 evaluation pass rate |
| Documentation & presentation | 5% | Diagrams, [docs/SCALING_ROADMAP.md](docs/SCALING_ROADMAP.md), [docs/EVALUATION.md](docs/EVALUATION.md), `README.md` |

---

## Quickstart

### Prerequisites
- **Python 3.10+** (verified on Python 3.13.12 on Windows 11; no GPU required)
- **Git** (for cloning) and a modern browser with WebGL enabled

### Installation & Run
```bash
# 1. Clone the repository
git clone https://github.com/rohini-saste/Agentic-AI-Orchestration-System.git
cd Agentic-AI-Orchestration-System

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS:      source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Optional) Enable NVIDIA NIM Mode with a free key from https://build.nvidia.com
cp .env.example .env
# Edit .env and set NVIDIA_API_KEY=nvapi-... (leave blank for deterministic Offline Mode)

# 5. Start the dashboard
python run.py
```

Open **http://localhost:8000** in your browser. *(A [Dockerfile](Dockerfile) and [docker-compose.yml](docker-compose.yml) are also included for containerized deployment; Docker build was not executed in this local environment.)*

### 3-Step First-Run Walkthrough
1. **Inspect Baseline**: Verify the header shows `WS: LIVE` and `MODE: OFFLINE` (or `NVIDIA NIM`). Click `CNC_01` in the 3D twin to inspect live 1 Hz telemetry.
2. **Trigger Fault**: Click **▶ Run Demo Scenario** in the top bar. `CNC_01` escalates from `WARNING` to `CRITICAL`, the SVG bus graph animates message hops, and the **Human Approval Required** modal pauses the workflow.
3. **Approve & Resolve**: Click **✓ Approve Recommended**. `OrchestrationAgent` stops `Line_1` in the simulated MES, creates a CMMS work order, dispatches `FM-BOT-01` in the 3D twin, and updates `digital_twin/factory.usda`.

---

## Architecture

![FactoryMind Architecture](docs/architecture.svg)

```mermaid
flowchart TB
    SIM["Factory Simulator (3x4 Machines @ 1 Hz)"] -->|telemetry.reading| BUS["InProcessAsyncBus (AbstractMessageBus)"]
    BUS <--> MON["MonitoringAgent"]
    BUS <--> PRED["PredictiveAgent"]
    BUS <--> DEC["DecisionAgent"]
    BUS <--> ORCH["OrchestrationAgent"]
    PRED & DEC & ORCH --> TOOLS["ToolRegistry (8 JSON-Schema Tools)"]
    TOOLS --> MEM["IncidentMemory (SQLite)"]
    TOOLS --> RAG["KnowledgeBaseRAG (NIM / TF-IDF)"]
    TOOLS --> EXT["Mock MES & CMMS"]
    DEC --> RULES["RulesEngine (YAML)"]
    DEC --> LLM["DualModeLLMClient (NVIDIA NIM / Offline)"]
    ORCH -->|AWAITING_APPROVAL| HUMAN["Human Supervisor"]
    HUMAN -->|incident.approval| BUS
    ORCH --> USD["OpenUSD (factory.usda)"] --> OV["Omniverse / Isaac Sim"]
    BUS -->|WebSocket /ws| UI["Three.js + Chart.js Dashboard"]
```

- **Event-Driven Bus Behind an Interface**: Agents communicate exclusively via `MessageEnvelope`s on `AbstractMessageBus` ([app/message_bus.py](app/message_bus.py)), allowing `InProcessAsyncBus` to be swapped for NATS or Kafka without touching agent code.
- **LLM Proposes, Rules Constrain**: `DecisionAgent` uses NVIDIA Nemotron for reasoning, but `RulesEngine` ([config/business_rules.yaml](config/business_rules.yaml)) enforces safety guardrails and overrides any under-conservative proposal.
- **Graceful Dual-Mode Fallback**: `DualModeLLMClient` ([app/llm_client.py](app/llm_client.py)) automatically falls back to deterministic rule-based reasoning and TF-IDF retrieval if `NVIDIA_API_KEY` is missing or an API call fails.
- **Human-in-the-Loop Gate**: Critical or high-cost actions (`stop_line`, `CRITICAL` severity, cost > \$500, downtime > 10 min) pause at `AWAITING_APPROVAL` until a supervisor responds.

---

## Workflow

```mermaid
sequenceDiagram
    autonumber
    participant Sim as FactorySimulator
    participant Bus as AsyncMessageBus
    participant Mon as MonitoringAgent
    participant Pred as PredictiveAgent
    participant Dec as DecisionAgent
    participant Orch as OrchestrationAgent
    participant Human as Human Supervisor

    Sim->>Bus: telemetry.reading
    Bus->>Mon: evaluate rolling z-score + thresholds
    Mon->>Bus: anomaly.detected
    Bus->>Orch: create Incident (DETECTED)
    Bus->>Pred: get_telemetry + RAG + RUL regression
    Pred->>Bus: prediction.ready
    Bus->>Orch: DETECTED -> ANALYZED
    Bus->>Dec: recall_incidents + Nemotron/Offline + RulesEngine
    Dec->>Bus: decision.ready
    Bus->>Orch: ANALYZED -> DECIDED
    alt Requires Human Approval
        Orch->>Orch: DECIDED -> AWAITING_APPROVAL
        Orch-->>Human: Approval Modal
        Human->>Bus: incident.approval (APPROVE/MODIFY/REJECT)
        Bus->>Orch: EXECUTING -> RESOLVED (or REJECTED)
    else Pre-Authorized (WARNING)
        Orch->>Orch: DECIDED -> EXECUTING -> RESOLVED
    end
```

```mermaid
stateDiagram-v2
    [*] --> DETECTED
    DETECTED --> ANALYZED
    ANALYZED --> DECIDED
    DECIDED --> AWAITING_APPROVAL : Critical / High-Cost
    DECIDED --> EXECUTING : Pre-Authorized
    AWAITING_APPROVAL --> EXECUTING : APPROVE / MODIFY
    AWAITING_APPROVAL --> REJECTED : REJECT
    EXECUTING --> RESOLVED : Success
    EXECUTING --> FAILED : Error
```

<details>
<summary>Worked Example: Real Trimmed JSON Payloads from an Actual Run (CNC_01 Bearing Wear)</summary>

1. **`anomaly.detected`** (`MonitoringAgent` → `PredictiveAgent`):
```json
{
  "sender": "MonitoringAgent",
  "recipient": "PredictiveAgent",
  "topic": "anomaly.detected",
  "type": "AnomalyEvent",
  "payload": {
    "incident_id": "INC-DFC55F31",
    "machine_id": "CNC_01",
    "line_id": "Line_1",
    "severity": "CRITICAL",
    "suspected_fault": "bearing_wear",
    "evidence": ["temperature=86.17 >= warning 75.0", "vibration=8.36 >= critical 6.5"]
  }
}
```
2. **`decision.ready`** (`DecisionAgent` → `OrchestrationAgent`):
```json
{
  "sender": "DecisionAgent",
  "recipient": "OrchestrationAgent",
  "topic": "decision.ready",
  "type": "DecisionResult",
  "payload": {
    "incident_id": "INC-DFC55F31",
    "severity": "CRITICAL",
    "primary_action": {
      "action_type": "stop_line",
      "rule_id": "RULE_CRIT_IMMINENT_FAILURE",
      "requires_human_approval": true,
      "rationale": "Based on CRITICAL bearing_wear with RUL 0.5h, proposing stop_line. Recalled 1 similar incident(s) (e.g. HIST-2025-114)."
    }
  }
}
```
</details>

---

## The Four Agents

| Agent | Responsibility | Subscribes to | Publishes | Tools Used | Key Technique |
|---|---|---|---|---|---|
| `MonitoringAgent` | Detect anomalies at 1 Hz and classify severity | `telemetry.reading` | `anomaly.detected`, `agent.activity` | `rolling_zscore`, `threshold_rules` | Rolling 30-tick z-score ($\|z\| \ge 3.5$) + per-machine thresholds |
| `PredictiveAgent` | Estimate failure risk, RUL, and maintenance advice | `anomaly.detected` | `prediction.ready`, `agent.activity` | `get_telemetry`, `query_knowledge_base` | `numpy.polyfit` linear trend extrapolation + RAG |
| `DecisionAgent` | Synthesize context and propose rule-checked actions | `prediction.ready` | `decision.ready`, `agent.activity` | `recall_incidents`, `query_knowledge_base`, `rules_engine` | Nemotron structured JSON / Offline fallback + YAML `RulesEngine` |
| `OrchestrationAgent` | Own incident state machine, HITL gate, and execution | `anomaly.detected`, `prediction.ready`, `decision.ready`, `incident.approval` | `agent.activity` | `stop_line`, `set_line_speed`, `create_work_order`, `dispatch_robot`, `notify_technician` | State machine + SQLite audit log + OpenUSD sync |

---

## NVIDIA Technology Mapping

| Technology | Role in FactoryMind | Where in Code | Status |
|---|---|---|---|
| **NVIDIA NIM** | Serves Nemotron and embedding models via OpenAI-compatible REST API | [app/llm_client.py](app/llm_client.py) | **Implemented** (hosted API + Offline fallback) |
| **Nemotron** | Structured JSON reasoning in `DecisionAgent` (`nvidia/llama-3.3-nemotron-super-49b-v1`) | [app/agents/decision.py](app/agents/decision.py) | **Implemented** (hosted API + Offline fallback) |
| **NVIDIA Embedding Models** | Encodes KB passages and queries (`nvidia/nv-embedqa-e5-v5`) | [app/rag.py](app/rag.py) | **Implemented** (hosted API + TF-IDF fallback) |
| **OpenUSD** | Canonical 3D scene graph (`factory.usda`) with live `factory:*` attributes | [digital_twin/usd_builder.py](digital_twin/usd_builder.py) | **Implemented** |
| **NVIDIA Omniverse** | Live RTX stage sync via Kit / `pxr` | [digital_twin/omniverse_live_sync.py](digital_twin/omniverse_live_sync.py) | **Sync Script Implemented** (requires RTX/Omniverse to run) |
| **NVIDIA NeMo** | Agent Toolkit, Evaluator, Retriever, Guardrails | [scripts/evaluate_agents.py](scripts/evaluate_agents.py), [app/rules_engine.py](app/rules_engine.py) | **Prototype Equivalents Implemented** |
| **NVIDIA Isaac Sim** | Physics-based AMR navigation & synthetic camera defects | [docs/OMNIVERSE_SETUP.md](docs/OMNIVERSE_SETUP.md) | **Designed** (simulated kinematically in Three.js) |

**Moving from Hosted NIM to Self-Hosted NIM**: Because `DualModeLLMClient` uses the OpenAI-compatible `/chat/completions` and `/embeddings` endpoints, migrating from NVIDIA's hosted cloud (`https://integrate.api.nvidia.com/v1`) to an on-premises RTX/DGX NIM container is a **one-line `.env` change** (`NVIDIA_BASE_URL=http://localhost:8080/v1`).

---

## Digital Twin (Omniverse / OpenUSD)

FactoryMind uses a two-layer digital twin:
1. **OpenUSD Stage (`digital_twin/factory.usda`)**: Programmatically regenerated on incident state changes with `/Factory/Line_1..3/<Machine_ID>` prims, `UsdPreviewSurface` materials, and custom attributes:
```usda
def Xform "CNC_01" (prepend apiSchemas = ["MaterialBindingAPI"]) {
    double3 xformOp:translate = (-9.00, 0.00, -6.00)
    rel material:binding = </Factory/Looks/Mat_Critical>
    custom string factory:status = "CRITICAL"
    custom float factory:riskScore = 0.924
    custom float factory:rul_hours = 0.49
    custom string factory:activeIncident = "INC-DFC55F31"
    custom string factory:recommendedAction = "stop_line"
}
```
2. **Browser 3D Twin (`app/static/twin3d.js`)**: Renders the identical 12-machine scene graph in Three.js with OrbitControls and click-to-inspect telemetry.

| Factory Event | Browser 3D Twin Change | OpenUSD (`factory.usda`) Change |
|---|---|---|
| Healthy baseline | Emerald green (`#10b981`) | `Mat_Healthy`, `WarningBeacon` invisible |
| `WARNING` anomaly | Amber (`#f59e0b`), pulsing beacon + alert label | `Mat_Warning`, `factory:status = "WARNING"` |
| `CRITICAL` anomaly | Crimson (`#ef4444`), pulsing beacon + alert label | `Mat_Critical`, `WarningBeacon` visible |
| `dispatch_robot` | `FM-BOT-01` glides along aisle to target machine | `/Factory/FM_BOT_01` `xformOp:translate` updated |
| `stop_line` | Line machines turn slate (`#64748b`) | `Mat_Stopped`, `factory:status = "STOPPED"` |

To sync inside Omniverse USD Composer on an RTX machine, run `python run.py` locally and execute `digital_twin/omniverse_live_sync.py` in Omniverse's Script Editor (see [docs/OMNIVERSE_SETUP.md](docs/OMNIVERSE_SETUP.md)). Locally, `factory.usda` generation and syntax are verified; live Omniverse Kit rendering requires an RTX GPU.

---

## Memory, RAG, and Guardrails

- **Contextual Memory ([app/memory.py](app/memory.py))**: Combines short-term per-incident context with a SQLite long-term store (`incidents` and `audit_log` tables, pre-seeded with 3 historical precedents: `HIST-2025-114`, `HIST-2026-009`, `HIST-2026-022`). Recalled precedents appear in `DecisionAgent` rationale and the UI modal.
- **Hybrid RAG ([app/rag.py](app/rag.py))**: Indexes 9 markdown manuals, SOPs, and safety policies from `knowledge_base/` into **35 chunks**, retrieving top-$k$ passages via NVIDIA `nv-embedqa-e5-v5` or local TF-IDF cosine similarity.
- **Declarative Guardrails ([config/business_rules.yaml](config/business_rules.yaml))**:
```yaml
- id: RULE_CRIT_IMMINENT_FAILURE
  priority: 100
  conditions: { severity: CRITICAL, max_rul_hours: 2.0 }
  required_action: stop_line
  requires_human_approval: true
```
- **Human-Approval Policy**: `stop_line`, any `CRITICAL` incident, actions costing `> $500`, or downtime `> 10 min` require explicit supervisor `APPROVE`, `MODIFY`, or `REJECT`.

---

## Optional Challenge: Semi-Autonomous Ecosystem

1. **Independent Agent Communication**: Already decoupled over `AbstractMessageBus`; swaps cleanly to NATS/Kafka for multi-node deployment.
2. **Contextual Memory**: SQLite precedent recall exists today; roadmap adds vector-indexed episodic memory learning from `MODIFY` overrides.
3. **External Knowledge Retrieval**: 9-doc RAG index exists today; roadmap connects to NVIDIA NeMo Retriever over live ERP/OEM PDFs.
4. **Multi-Agent Collaboration**: Roadmap adds `RootCauseDebate` threads correlating upstream CNC chatter with downstream vision defects.
5. **Omniverse Live State**: `factory.usda` + `omniverse_live_sync.py` exist today; roadmap adds Omniverse Nucleus Live Sync + Isaac Sim path validation.
6. **Human Escalation**: Single-tier HITL gate exists today; roadmap adds multi-tier escalation (Line Lead → Plant Manager → Safety Officer). See [docs/SCALING_ROADMAP.md](docs/SCALING_ROADMAP.md).

---

## API Reference

| Method & Path | Description |
|---|---|
| `GET /` | Serves the 3D dashboard ([app/static/index.html](app/static/index.html)) |
| `GET /api/health` | Runtime health, active `llm_mode`, `model_name`, `kb_chunks`, and tick count |
| `GET /api/factory` | Current 12-machine factory and `FM-BOT-01` snapshot |
| `GET /api/telemetry/{machine_id}` | Recent 1 Hz telemetry history (`limit=60`) |
| `GET /api/incidents` | Active and historical SQLite incidents |
| `GET /api/incidents/{incident_id}` | Full `IncidentRecord` with transitions |
| `POST /api/incidents/{incident_id}/approve` | Submit `APPROVE`, `REJECT`, or `MODIFY` decision |
| `POST /api/inject-fault` | Inject fault (`bearing_wear`, `overheating`, `motor_overload`, `hydraulic_pressure_drop`, `vision_defect_spike`, `conveyor_jam`) |
| `POST /api/random-incidents` | Toggle automatic random fault injection |
| `POST /api/demo-scenario` | Trigger scripted `CNC_01` bearing wear scenario |
| `POST /api/reset` | Restore all lines to `HEALTHY` and reset `FM-BOT-01` |
| `GET /api/agents` | Per-agent call counts, average latency, and status |
| `GET /api/messages` | Recent `MessageEnvelope` trace (`limit=50`) |
| `GET /api/audit-export` | Export immutable `audit_trail` + `incidents` JSON |
| `WS /ws` | Live stream of `init`, `tick`, `state_update`, and `bus_event` frames |

---

## Configuration

| Variable | Default | Description |
|---|---|---|
| `NVIDIA_API_KEY` | `""` | Free key from `build.nvidia.com`; empty triggers Offline Mode |
| `NVIDIA_BASE_URL` | `https://integrate.api.nvidia.com/v1` | OpenAI-compatible NIM base URL |
| `NVIDIA_NEMOTRON_MODEL` | `nvidia/llama-3.3-nemotron-super-49b-v1` | Reasoning model for `DecisionAgent` |
| `NVIDIA_EMBEDDING_MODEL` | `nvidia/nv-embedqa-e5-v5` | Embedding model for `KnowledgeBaseRAG` |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | FastAPI server bind address and port |
| `LOG_LEVEL` | `INFO` | Python logging level |
| `SIMULATOR_TICK_SECONDS` | `1.0` | Telemetry generation interval in seconds |
| `DB_PATH` | `factorymind.db` | SQLite database path |
| `USD_OUTPUT_PATH` | `digital_twin/factory.usda` | Live OpenUSD stage output path |

---

## Testing and Evaluation

```bash
# Run unit & end-to-end pytest suite
pytest -v

# Run 6-scenario evaluation harness (writes docs/EVALUATION.md)
python scripts/evaluate_agents.py
```

**Latest Verified Results (Offline Mode)**:
- **Pytest (`7/7` passed in `0.88s`)**: `test_bus.py` (pub/sub & wildcards), `test_monitoring.py` (z-score + threshold detection), `test_predictive.py` (RUL & RAG), `test_rules_engine.py` (YAML guardrails & auto-approval), `test_offline_mode.py` (graceful fallback), `test_workflow_e2e.py` (full 4-agent lifecycle + HITL approval + OpenUSD output).
- **Evaluation Harness ([docs/EVALUATION.md](docs/EVALUATION.md))**: **6/6 scenarios passed (100% pass rate, 100% rule compliance, 62.15 ms mean E2E latency)**:

| Machine | Injected Fault | Severity | Action | Final State | E2E (ms) |
|---|---|---|---|---|---|
| `CNC_01` | `bearing_wear` | `CRITICAL` | `stop_line` | `RESOLVED` | 76.24 |
| `ARM_01` | `motor_overload` | `CRITICAL` | `stop_line` | `RESOLVED` | 62.40 |
| `CONV_02` | `conveyor_jam` | `CRITICAL` | `stop_line` | `RESOLVED` | 68.12 |
| `PRESS_01` | `hydraulic_pressure_drop` | `CRITICAL` | `stop_line` | `RESOLVED` | 56.43 |
| `CAM_02` | `vision_defect_spike` | `WARNING` | `reduce_line_speed` | `RESOLVED` | 53.22 |
| `CNC_03` | `overheating` | `CRITICAL` | `stop_line` | `RESOLVED` | 56.46 |

---

## Project Structure

```text
├── run.py                          # Single-command launcher (http://localhost:8000)
├── requirements.txt                # Python dependencies
├── pytest.ini                      # Pytest & asyncio configuration
├── .env.example                    # Environment variable template
├── Makefile / Dockerfile / docker-compose.yml
├── config/business_rules.yaml      # Declarative YAML safety & escalation rules
├── knowledge_base/*.md             # 9 equipment manuals, SOPs, and maintenance logs
├── app/
│   ├── main.py                     # FastAPI + WebSocket server & runtime
│   ├── config.py                   # Pydantic settings
│   ├── schemas.py                  # Typed Pydantic v2 models
│   ├── llm_client.py               # Dual-mode NVIDIA NIM + Offline client
│   ├── message_bus.py              # AbstractMessageBus + InProcessAsyncBus
│   ├── memory.py                   # Short-term + SQLite long-term memory & audit log
│   ├── rag.py                      # Hybrid NVIDIA Embeddings / TF-IDF cosine RAG
│   ├── rules_engine.py             # YAML rule validator & safety guardrails
│   ├── tools.py                    # 8 JSON-schema agent tools
│   ├── workflow.py                 # Incident state machine
│   ├── agents/                     # monitoring.py, predictive.py, decision.py, orchestrator.py
│   ├── simulator/                  # factory.py, machines.py, faults.py
│   ├── integrations/               # mock_mes.py, mock_cmms.py
│   └── static/                     # index.html, styles.css, twin3d.js, app.js
├── digital_twin/                   # usd_builder.py, omniverse_live_sync.py
├── scripts/                        # demo_scenario.py, evaluate_agents.py
├── docs/                           # ARCHITECTURE.md, WORKFLOW.md, NVIDIA_TECH_MAPPING.md, EVALUATION.md, etc.
└── tests/                          # 6 pytest modules (7 tests)
```

---

## Troubleshooting / FAQ

- **Port 8000 already in use**: Set `PORT=8001` in `.env` or stop the existing process before running `python run.py`.
- **No `NVIDIA_API_KEY`**: Leave it blank; FactoryMind runs cleanly in `OFFLINE` mode using deterministic reasoning and TF-IDF RAG.
- **NIM rate limits or timeouts**: `DualModeLLMClient` retries up to `llm_max_retries` (2) and automatically falls back to `OFFLINE` mode without crashing.
- **Blank 3D canvas**: Ensure hardware acceleration / WebGL is enabled in your browser and CDN access to `cdn.jsdelivr.net` (Three.js / Chart.js) is available.
- **WebSocket shows `RECONNECTING`**: Hard-refresh (`Ctrl+Shift+R`) after restarting `python run.py`; the client auto-reconnects every 1.5 s.
- **Missing module errors**: Activate `.venv` before running `python run.py` or `pytest -v`.

---

## Limitations and Roadmap

- **Verified Scope**: All 7 pytest tests, the 6-scenario evaluation harness (Offline Mode), REST/WebSocket end-to-end API flows, and the Approval Modal UI ([approval_modal.png](docs/screenshots/approval_modal.png)) are verified; NVIDIA NIM cloud calls require a live `NVIDIA_API_KEY`, and `omniverse_live_sync.py` requires an RTX workstation with Omniverse Kit.
- **Next Steps**: Swap `InProcessAsyncBus` for NATS/Kafka, connect real OPC-UA/MQTT PLC streams, and integrate Isaac Sim Nav2 path planning (see [docs/SCALING_ROADMAP.md](docs/SCALING_ROADMAP.md)).

---

## Author, License, and Acknowledgements

- **Author**: Rohini Saste (`rohinisaste5027@gmail.com` • [GitHub](https://github.com/rohini-saste))
- **Submission**: Internship Technical Challenge — *24 Media Films* (Agentic AI Orchestration System using NVIDIA Infrastructure & Omniverse)
- **License**: [MIT License](LICENSE)
- **Acknowledgements**: [NVIDIA build.nvidia.com](https://build.nvidia.com), [OpenUSD](https://openusd.org), [Three.js](https://threejs.org), [Chart.js](https://www.chartjs.org), [FastAPI](https://fastapi.tiangolo.com)
