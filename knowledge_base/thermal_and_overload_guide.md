# Thermal Management & Motor Overload Troubleshooting Guide

## Overheating Diagnostics
Industrial motors and spindles experience exponential insulation degradation above their rated thermal class (typically 80°C–90°C housing temperature).
- **Early Thermal Drift (68°C–78°C)**: Inspect cooling fan airflow, heat exchanger coolant flow, and ambient enclosure temperature.
- **Critical Thermal Runaway (> 80°C)**: Immediate load reduction or line stop is required to prevent stator winding insulation breakdown.

## Motor Overload Diagnostics
Sustained current draw > 130% of nominal rating indicates mechanical binding, bearing drag, or excessive cutting/forming load.
- Always correlate motor current with RPM and vibration:
  - High current + low RPM = mechanical jam or seizure.
  - High current + high vibration = bearing wear or shaft misalignment.
  - High current + high temperature = sustained overload / thermal derating.
