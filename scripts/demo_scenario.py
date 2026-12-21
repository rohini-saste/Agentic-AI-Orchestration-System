"""Scripted end-to-end demo driver for FactoryMind video recording.

Run while `python run.py` is active at http://localhost:8000:
    python scripts/demo_scenario.py
"""

from __future__ import annotations

import time
import httpx

BASE_URL = "http://localhost:8000"


def main() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        print("[1/4] Resetting factory to healthy baseline...")
        client.post("/api/reset").raise_for_status()
        time.sleep(2.0)

        print("[2/4] Triggering Line 1 CNC_01 Spindle Bearing Wear demo scenario...")
        resp = client.post("/api/demo-scenario").json()
        print("      ->", resp)

        print("[3/4] Waiting for agents to reach AWAITING_APPROVAL...")
        target_inc = None
        for _ in range(20):
            data = client.get("/api/incidents").json()
            for inc in data.get("active", []):
                if inc["machine_id"] == "CNC_01" and inc["state"] == "AWAITING_APPROVAL":
                    target_inc = inc
                    break
            if target_inc:
                break
            time.sleep(1.0)

        if not target_inc:
            print("Timed out waiting for AWAITING_APPROVAL.")
            return

        print(f"      -> Incident {target_inc['incident_id']} is AWAITING_APPROVAL!")
        print("      -> Open http://localhost:8000 to approve via the UI, or press Enter here to auto-approve.")
        input("Press Enter to approve via API (or Ctrl+C if you approved in browser)... ")

        print("[4/4] Approving action via REST API...")
        app_res = client.post(
            f"/api/incidents/{target_inc['incident_id']}/approve",
            json={"decision": "APPROVE", "notes": "Approved during live demo", "approver": "Floor Supervisor"},
        ).json()
        print("      ->", app_res)


if __name__ == "__main__":
    main()
