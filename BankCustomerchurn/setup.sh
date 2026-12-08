#!/bin/bash
# Install project packages locally; never uses sudo or a global pip install.
set -euo pipefail
PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"
export PYTHONPYCACHEPREFIX="$PROJECT_DIR/.cache/pycache"
if [ ! -x .venv/bin/python ]; then
  if [ -z "${PROJECT_PYTHON:-}" ]; then
    PROJECT_PYTHON=python3
  fi
  if ! "$PROJECT_PYTHON" -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
    echo 'Python 3.10 or newer is required (3.12 recommended). Install it and retry.' >&2
    exit 1
  fi
  "$PROJECT_PYTHON" -m venv .venv
fi
.venv/bin/python -m pip install --no-input --keyring-provider disabled \
  --cache-dir "$PROJECT_DIR/.cache/pip" --timeout 20 --retries 1 -r requirements.txt
.venv/bin/python -m pip freeze > installed-versions.txt
cp installed-versions.txt requirements-lock.txt
echo 'Setup complete. Next: bash run.sh local'
