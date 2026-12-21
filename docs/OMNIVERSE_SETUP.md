# NVIDIA Omniverse, OpenUSD & Isaac Sim Setup Guide

FactoryMind uses a **two-layer digital twin** so the full system runs on any laptop with zero GPU, while remaining 100% compatible with NVIDIA Omniverse on RTX workstations.

## 1. Live OpenUSD Stage (`digital_twin/factory.usda`)
As FactoryMind runs, `digital_twin/usd_builder.py` continuously updates `digital_twin/factory.usda` with:
- Hierarchy: `/Factory/Line_1..3/<Machine_ID>` and `/Factory/FM_BOT_01`
- Materials: `Mat_Healthy` (green), `Mat_Warning` (amber), `Mat_Critical` (red), `Mat_Stopped` (slate)
- Custom USD attributes on every machine prim:
  - `factory:status`
  - `factory:riskScore`
  - `factory:rul_hours`
  - `factory:activeIncident`
  - `factory:recommendedAction`

## 2. Running in Omniverse USD Composer / Kit
1. Start FactoryMind locally:
   ```bash
   python run.py
   ```
2. Open **NVIDIA Omniverse USD Composer** (or Kit App) on an RTX workstation.
3. Open **Window → Script Editor** and run:
   ```python
   exec(open(r"d:\Downloads\Projects\Agentic AI Orchestration System\digital_twin\omniverse_live_sync.py").read())
   ```
4. `omniverse_live_sync.py` opens `factory.usda`, polls `http://localhost:8000/api/factory` every 1 second, rebinds materials, toggles `/Factory/Line_*/<Machine>/WarningBeacon` visibility, updates custom attributes, and animates `/Factory/FM_BOT_01`.

## 3. Nucleus Live Sync & Isaac Sim Extension (Production Path)
- **Nucleus Live Sync**: Publish `factory.usda` to an Omniverse Nucleus server (`omniverse://localhost/Projects/FactoryMind/factory.usda`) so multiple engineers, planners, and Isaac Sim instances share live stage deltas.
- **Isaac Sim Robot Dispatch**: Replace the kinematic `SetTranslate` call on `FM_BOT_01` with a Nav2/Isaac Sim AMR controller subscribing to `dispatch_robot` events, plus Replicator synthetic defect generation for `CAM_02` / `CAM_03`.
- **Self-Hosted NIM**: Point `NVIDIA_BASE_URL` in `.env` from `https://integrate.api.nvidia.com/v1` to your local on-prem NIM container (`http://localhost:8080/v1`) with zero code changes.
