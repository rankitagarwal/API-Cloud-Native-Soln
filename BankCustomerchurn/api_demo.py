"""Capture four real API requests without saving API keys."""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

BASE = os.environ.get("PREFECT_API_URL", "").rstrip("/")
KEY = os.environ.get("PREFECT_API_KEY", "")
ENVIRONMENT = "local" if urlsplit(BASE).hostname in {"localhost", "127.0.0.1"} else "cloud"
OUT = Path(__file__).resolve().parent / "outputs" / "api" / ENVIRONMENT


def request(label, path, body=None, expected_status=200):
    method = "GET" if body is None else "POST"
    headers = {"Content-Type": "application/json"}
    if KEY:
        headers["Authorization"] = f"Bearer {KEY}"
    req = Request(BASE + path, data=None if body is None else json.dumps(body).encode(),
                  headers=headers, method=method)
    try:
        with urlopen(req, timeout=60) as response:
            status = response.status
            result = json.load(response)
    except HTTPError as error:
        status = error.code
        result = json.loads(error.read().decode())
    record = {"captured_at_utc": datetime.now(timezone.utc).isoformat(),
              "environment": ENVIRONMENT, "expected_status": expected_status,
              "method": method, "url": BASE + path, "request_body": body,
              "http_status": status, "response": result}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{label}.json").write_text(json.dumps(record, indent=2))
    print(f"{label}: {method} {path} -> HTTP {status}")
    print(json.dumps(result, indent=2))
    if status != expected_status:
        raise RuntimeError(f"{label}: expected HTTP {expected_status}, received {status}")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--deployment-id", required=True)
    args = parser.parse_args()
    if not BASE:
        parser.error("Set PREFECT_API_URL to the workspace API URL first")
    deployment = request("01_deployment_and_schedule", f"/deployments/{args.deployment_id}")
    request("02_flow", f"/flows/{deployment['flow_id']}")
    runs = request("03_latest_run", "/flow_runs/filter", {
        "deployments": {"id": {"any_": [args.deployment_id]}},
        "sort": "START_TIME_DESC", "limit": 1,
        "flow_runs": {"state": {"type": {"any_": ["COMPLETED"]}}},
    })
    if not runs:
        raise SystemExit("No completed run yet. Wait for a scheduled run, then retry.")
    request("04_logs", "/logs/filter", {
        "logs": {"flow_run_id": {"any_": [runs[0]['id']]}},
        "sort": "TIMESTAMP_ASC", "limit": 30,
    })
    request("05_not_found", "/flows/00000000-0000-0000-0000-000000000000", expected_status=404)
