# 6-Axis Robotic Arm (Model FM-ARM-R6) Maintenance Guide

## Overview
The FM-ARM-R6 performs precision pick-and-place, machine tending, and sub-assembly transfers.
Nominal operating envelope:
- Joint actuator temperature: 38°C – 55°C (Warning > 68°C, Critical > 80°C)
- Base vibration: 0.4 – 1.5 mm/s (Warning > 3.2 mm/s, Critical > 5.0 mm/s)
- Servo motor current: 8 – 15 A (Warning > 20 A, Critical > 26 A)

## Failure Modes
- **Motor Overload**: Caused by payload obstruction, harmonic drive binding, or brake drag. Current spikes above 20 A with elevated joint temperature.
- **Overheating**: Ambient heat buildup or cooling fan blockage causing joint temperatures above 75°C, triggering servo thermal derating.

## Troubleshooting SOP
1. Verify servo bus current and check for mechanical collision or gripper jam.
2. If motor current > 26 A or temperature > 80°C, execute controlled line stop and dispatch inspection robot or technician to clear obstruction.
3. Log fault in CMMS with joint axis telemetry snapshot.
