"""Wait for three genuine scheduled runs, then capture REST evidence."""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
BASE = os.environ.get("PREFECT_API_URL", "http://127.0.0.1:8420/api").rstrip("/")


def api(path, body):
    headers = {"Content-Type": "application/json"}
    if os.environ.get("PREFECT_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['PREFECT_API_KEY']}"
    with urlopen(Request(BASE + path, data=json.dumps(body).encode(), headers=headers), timeout=30) as r:
        return json.load(r)


if __name__ == "__main__":
    deadline = time.monotonic() + 600
    count = -1
    deployment = None
    while time.monotonic() < deadline:
        deployments = api("/deployments/filter", {
            "deployments": {"name": {"any_": ["telco-every-two-minutes"]}}, "limit": 1})
        if deployments:
            deployment = deployments[0]
            runs = api("/flow_runs/filter", {
                "deployments": {"id": {"any_": [deployment["id"]]}},
                "flow_runs": {"state": {"type": {"any_": ["COMPLETED"]}}},
                "sort": "START_TIME_ASC", "limit": 30})
            runs = [r for r in runs if r.get("auto_scheduled")]
            if len(runs) != count:
                count = len(runs)
                print(f"Completed scheduled runs: {count}/3", flush=True)
            if count >= 3:
                break
        time.sleep(5)
    else:
        raise SystemExit("Timed out: three scheduled runs did not complete")
    environment = "local" if "127.0.0.1" in BASE or "localhost" in BASE else "cloud"
    folder = ROOT / "outputs" / "evidence" / environment
    folder.mkdir(parents=True, exist_ok=True)
    summary = {
        "environment": environment, "api_base": BASE,
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "deployment_id": deployment["id"], "deployment": deployment,
        "completed_scheduled_runs": runs,
        "scheduled_intervals_seconds": [
            (datetime.fromisoformat(b["expected_start_time"]) -
             datetime.fromisoformat(a["expected_start_time"])).total_seconds()
            for a, b in zip(runs, runs[1:])],
    }
    (folder / "scheduled_runs.json").write_text(json.dumps(summary, indent=2))
    env = dict(os.environ, PREFECT_API_URL=BASE)
    result = subprocess.run([sys.executable, str(ROOT / "api_demo.py"),
                             "--deployment-id", deployment["id"]],
                            env=env, capture_output=True, text=True)
    (folder / "api_client_transcript.txt").write_text(result.stdout + result.stderr)
    if result.returncode:
        raise SystemExit("API capture failed. Check the saved transcript.")
    print(f"Saved {len(runs)} real scheduled runs, interval checks and five API tests to {folder}")
