# Digital Twin & Autonomous Mobile Robot (FM-BOT-01) Dispatch SOP

## Overview
FactoryMind maintains a live OpenUSD digital twin (`digital_twin/factory.usda`) synchronized with all 3 production lines and the autonomous mobile inspection robot `FM-BOT-01`.

## Robot Dispatch Protocol
When an anomaly is classified as `CRITICAL` or involves a mechanical jam/thermal hazard, `OrchestrationAgent` may dispatch `FM-BOT-01` via the MES/CMMS integration:
- `FM-BOT-01` navigates from its charging dock `(0, 0, 0)` along the central aisle to the target machine coordinates.
- Equipped with FLIR thermal imaging, ultrasonic acoustic sensor, and 4K optical camera.
- Live position and target status are mirrored in both the Three.js browser twin and the OpenUSD stage attributes (`factory:status`, `factory:riskScore`, `factory:rul_hours`).
