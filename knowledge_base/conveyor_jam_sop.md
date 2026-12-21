# Smart Conveyor System (Model FM-CONV-300) Jam & Drive SOP

## Overview
The FM-CONV-300 links CNC mills, robotic arms, and inspection stations across each line.
Nominal operating envelope:
- Drive motor temperature: 35°C – 50°C (Warning > 65°C, Critical > 78°C)
- Drive current: 5 – 10 A (Warning > 14 A, Critical > 18 A)
- Belt speed / RPM: 1,200 – 1,800 RPM (Jam causes sudden drop < 600 RPM)
- Throughput: 45 – 60 units/min

## Conveyor Jam Signature
A mechanical jam causes an immediate throughput collapse (near 0–15 units/min), a sharp RPM drop (< 600 RPM), and a simultaneous motor current spike (> 16 A) as the VFD attempts to maintain torque.

## Corrective Procedure
1. **Immediate Containment**: Stop the line to prevent belt shearing or VFD IGBT thermal trip.
2. **Clearance**: Dispatch mobile maintenance robot (FM-BOT-01) to inspect photo-eye sensors and guide rails, or notify floor technician.
3. **Restart**: Resume at 60% speed for 5 minutes to verify jam-free flow before returning to 100%.
