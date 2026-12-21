# Vision Quality Inspection Station (Model FM-CAM-4K) Calibration & Defect SOP

## Overview
The FM-CAM-4K performs automated optical inspection (AOI) at the end of each production line.
Nominal operating envelope:
- Defect rate: 0.2% – 1.8% (Warning > 4.5%, Critical > 8.0%)
- Throughput: 45 – 60 units/min
- Camera housing temperature: 32°C – 48°C

## Vision Defect Spike Causes
1. **Upstream Machining Chatter**: Preceded by CNC vibration increase, producing surface finish defects.
2. **Lighting / Lens Contamination**: Sudden defect spike without upstream mechanical anomaly.
3. **Line Speed Overrun**: Motion blur or fixture misalignment at high belt speeds.

## Corrective Procedure
1. Reduce line speed to 60% to verify if defect rate stabilizes.
2. Dispatch mobile inspection robot or notify QA technician to inspect lens ring-light and upstream fixture alignment.
3. Quarantine recent batch in MES if defect rate exceeded 8.0%.
