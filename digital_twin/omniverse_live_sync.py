"""Omniverse Kit / USD Composer / Isaac Sim Live Sync Script.

Run inside NVIDIA Omniverse Kit's Script Editor (or via Isaac Sim Python):
    exec(open("digital_twin/omniverse_live_sync.py").read())

This script opens digital_twin/factory.usda, polls the FactoryMind REST API
(http://localhost:8000/api/factory), recolors machine prims (green/amber/red),
toggles WarningBeacon visibility, updates custom USD attributes, and animates
the mobile inspection robot FM-BOT-01 along its dispatch path.
"""

from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

FACTORYMIND_API = "http://localhost:8000/api/factory"
STAGE_PATH = str(Path(__file__).resolve().parent / "factory.usda")

STATUS_MATERIALS = {
    "HEALTHY": "/Factory/Looks/Mat_Healthy",
    "WARNING": "/Factory/Looks/Mat_Warning",
    "CRITICAL": "/Factory/Looks/Mat_Critical",
    "STOPPED": "/Factory/Looks/Mat_Stopped",
    "MAINTENANCE": "/Factory/Looks/Mat_Warning",
}


def sync_once_with_pxr(stage, snapshot: dict) -> None:
    """Apply live FactoryMind snapshot to an open pxr.Usd.Stage."""
    from pxr import Gf, UsdGeom, UsdShade  # type: ignore

    for m in snapshot.get("machines", []):
        prim_path = f"/Factory/{m['line_id']}/{m['machine_id']}"
        prim = stage.GetPrimAtPath(prim_path)
        if not prim.IsValid():
            continue

        status = m.get("status", "HEALTHY")
        mat_path = STATUS_MATERIALS.get(status, STATUS_MATERIALS["HEALTHY"])
        mat_prim = stage.GetPrimAtPath(mat_path)
        if mat_prim.IsValid():
            UsdShade.MaterialBindingAPI(prim).Bind(UsdShade.Material(mat_prim))

        # Update custom FactoryMind USD attributes
        prim.GetAttribute("factory:status").Set(str(status))
        prim.GetAttribute("factory:riskScore").Set(float(m.get("risk_score", 0.0)))
        prim.GetAttribute("factory:rul_hours").Set(float(m.get("rul_hours", 120.0)))
        prim.GetAttribute("factory:activeIncident").Set(str(m.get("active_incident_id", "")))
        prim.GetAttribute("factory:recommendedAction").Set(str(m.get("recommended_action", "")))

        # Toggle WarningBeacon prim visibility
        beacon = stage.GetPrimAtPath(f"{prim_path}/WarningBeacon")
        if beacon.IsValid():
            img = UsdGeom.Imageable(beacon)
            if status in ("WARNING", "CRITICAL"):
                img.MakeVisible()
            else:
                img.MakeInvisible()

    # Animate mobile robot FM-BOT-01
    robot = snapshot.get("robot", {})
    bot_prim = stage.GetPrimAtPath("/Factory/FM_BOT_01")
    if bot_prim.IsValid():
        pos = robot.get("position", [0.0, 0.0, 11.0])
        xform = UsdGeom.XformCommonAPI(bot_prim)
        xform.SetTranslate(Gf.Vec3d(float(pos[0]), 0.45, float(pos[2])))


def run_omniverse_sync(poll_interval: float = 1.0, max_iterations: int | None = None) -> None:
    """Open stage in Omniverse Kit / USD Python and sync continuously."""
    try:
        import omni.usd  # type: ignore
        ctx = omni.usd.get_context()
        ctx.open_stage(STAGE_PATH)
        stage = ctx.get_stage()
    except ImportError:
        from pxr import Usd  # type: ignore
        stage = Usd.Stage.Open(STAGE_PATH)

    iteration = 0
    while max_iterations is None or iteration < max_iterations:
        iteration += 1
        try:
            with urllib.request.urlopen(FACTORYMIND_API, timeout=2.0) as resp:
                snapshot = json.loads(resp.read().decode("utf-8"))
            sync_once_with_pxr(stage, snapshot)
        except Exception as exc:
            print(f"[OmniverseSync] Poll error: {exc}")
        time.sleep(poll_interval)


if __name__ == "__main__":
    print(f"Starting Omniverse Live Sync against {FACTORYMIND_API} -> {STAGE_PATH}")
    run_omniverse_sync()
