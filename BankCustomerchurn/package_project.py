"""Make a portable archive without local environments, databases or credentials."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "Telco_Assignment_ABCD.zip"
EXCLUDED_DIRS = {".venv", ".cache", ".prefect", "__pycache__", "node_modules", ".git", "rendered"}
EXCLUDED_NAMES = {".env", ".DS_Store"}


def included(path):
    relative = path.relative_to(ROOT)
    return (path.is_file() and not any(part in EXCLUDED_DIRS for part in relative.parts)
            and path.name not in EXCLUDED_NAMES and path.suffix != ".zip"
            and path.name != "manifest.json")


if __name__ == "__main__":
    files = sorted(p for p in ROOT.rglob("*") if included(p))
    manifest = {"project": "Telco assignment ABCD", "cloud_verified": False,
                "files": [{"path": str(p.relative_to(ROOT)), "bytes": p.stat().st_size,
                           "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]}
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    with ZipFile(ARCHIVE, "w", ZIP_DEFLATED) as z:
        for p in files + [ROOT / "manifest.json"]:
            z.write(p, Path("telco-churn") / p.relative_to(ROOT))
    with ZipFile(ARCHIVE) as z:
        if z.testzip():
            raise RuntimeError("Archive verification failed")
    print(f"Archive verified: {ARCHIVE} ({ARCHIVE.stat().st_size / 1024**2:.2f} MB)")
