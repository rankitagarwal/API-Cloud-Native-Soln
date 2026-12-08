#!/bin/bash
# Usage: bash run.sh local | once | serve | api DEPLOYMENT_UUID
set -euo pipefail
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"
export PREFECT_HOME="$PROJECT_DIR/.prefect"
export MPLCONFIGDIR="$PROJECT_DIR/.cache/matplotlib"
export XDG_CACHE_HOME="$PROJECT_DIR/.cache"
export PYTHONPYCACHEPREFIX="$PROJECT_DIR/.cache/pycache"
export PREFECT_SERVER_ANALYTICS_ENABLED=false
case "${1:-local}" in
  local) exec .venv/bin/python pipeline.py ;;
  login) exec .venv/bin/prefect cloud login ;;
  server) export PREFECT_UI_API_URL="http://127.0.0.1:${PROJECT_PREFECT_PORT:-8420}/api"; exec .venv/bin/prefect server start --host 127.0.0.1 --port "${PROJECT_PREFECT_PORT:-8420}" ;;
  once) exec .venv/bin/python flow.py ;;
  serve) exec .venv/bin/python flow.py --serve ;;
  local-serve) export PREFECT_API_URL=http://127.0.0.1:8420/api; exec .venv/bin/python flow.py --serve ;;
  evidence) export PREFECT_API_URL="${PREFECT_API_URL:-http://127.0.0.1:8420/api}"; exec .venv/bin/python collect_evidence.py ;;
  api) exec .venv/bin/python api_demo.py --deployment-id "${2:?Supply the deployment UUID}" ;;
  *) echo 'Usage: bash run.sh {local|login|server|once|serve|api DEPLOYMENT_UUID}'; exit 2 ;;
esac
