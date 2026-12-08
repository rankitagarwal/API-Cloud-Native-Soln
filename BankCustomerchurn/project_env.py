"""Keep project-owned runtime files inside this project directory."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ["PREFECT_LOGGING_EXTRA_LOGGERS"] = "pipeline"
for variable, folder in {
    "PREFECT_HOME": ".prefect",
    "MPLCONFIGDIR": ".cache/matplotlib",
    "XDG_CACHE_HOME": ".cache",
}.items():
    destination = ROOT / folder
    destination.mkdir(parents=True, exist_ok=True)
    os.environ[variable] = str(destination)
