# FactoryMind — Simple Step-by-Step Video Script (2–3 Minutes)

**Before you press Record:**
1. Run `.\.venv\Scripts\python.exe run.py` in your terminal.
2. Open **http://localhost:8000** in your browser.
3. Wait 2–3 seconds until the top badge says **`WS: LIVE`** and **`SYSTEM: HEALTHY`**.

---

## Step 1: Intro (0:00 – 0:25)
- **Where to click**: Don't click anything yet — just move your mouse slowly over the **3D factory on the left** (or drag it slightly to rotate the 3D view).
- **What is on screen**: 12 green machines on 3 production lines, and the top bar showing `MODE: OFFLINE`.
- **Say this**:
  > "Hi! This is **FactoryMind** — an AI-powered smart factory system with a live 3D digital twin. It runs on a normal laptop with no GPU. If you add an NVIDIA API key, it uses NVIDIA Nemotron; otherwise, it automatically runs in safe Offline Mode."

---

## Step 2: Show Machine Telemetry (0:25 – 0:50)
- **Where to click**: Click on the green **`CNC_01`** machine in the 3D factory (front-left machine on Line 1).
- **What happens**: A small info box pops up on the right side of the 3D view, and the **Real-Time Telemetry** line chart at the bottom-left starts showing `CNC_01` live temperature, vibration, and current.
- **Say this**:
  > "We are simulating 12 machines across 3 production lines sending live sensor data every second. On the right side, we have 4 specialized AI agents — Monitoring, Predictive, Decision, and Orchestrator — that talk to each other through an async message bus."

---

## Step 3: Trigger a Machine Problem (0:50 – 1:25)
- **Where to click**: Click the green **`▶ Run Demo Scenario`** button at the **top-right** of the screen.
- **What happens**:
  1. `CNC_01` in the 3D factory turns **Red** with a pulsing alert label.
  2. The **Async Message Bus Flow** diagram on the right lights up from **Monitoring → Predictive → Decision → Orchestrator**.
  3. New messages appear in the **Live Agent Reasoning & Tool Feed** showing the agents checking manuals (RAG) and past incidents (Memory).
  4. A popup box titled **`HUMAN APPROVAL REQUIRED`** appears in the center of the screen.
- **Say this**:
  > "Now let's click **Run Demo Scenario** to simulate a bearing failure on CNC_01. Immediately, the Monitoring Agent spots the spike, the Predictive Agent estimates how much time is left before breakdown, and the Decision Agent checks past incidents and safety rules. Because stopping a production line is a big decision, the Orchestrator pauses and asks a human for approval."

---

## Step 4: Approve the Fix (1:25 – 2:00)
- **Where to click**: Inside the **`HUMAN APPROVAL REQUIRED`** popup, point to the **Risk Level / Est. Downtime / Est. Cost** boxes, then click the green **`✓ Approve Recommended`** button at the bottom of the popup.
- **What happens**:
  1. The popup closes.
  2. In the 3D factory, **Line 1 turns grey (STOPPED)** so the machine doesn't break.
  3. The green mobile robot **`🤖 FM-BOT-01`** drives over to `CNC_01` to inspect it.
  4. In the **Incident History** table (bottom-right), the incident state changes to **`RESOLVED`**.
- **Say this**:
  > "Here the supervisor can see the exact reason, cost, and downtime before deciding. I'll click **Approve Recommended**. Right away, the system stops Line 1 safely, creates a maintenance work order, and dispatches the inspection robot FM-BOT-01 in the 3D digital twin — while also updating the OpenUSD file for NVIDIA Omniverse."

---

## Step 5: Export Audit & Wrap Up (2:00 – 2:20)
- **Where to click**: Click **`Export Audit JSON`** in the **top-right** bar (this downloads the log file), and optionally click **`Reset Factory`** to show everything turning green again.
- **Say this**:
  > "Every step is saved in an audit log for compliance, and our automated test suite verifies 100% rule compliance across 6 different factory fault scenarios. Thank you for watching!"
