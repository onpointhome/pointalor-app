from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any

from govc_config import repo_root

# TRACE: ARCH-004
# TRACE: DEC-001

TRACE_MARKER = "TRACE:"
SCAN_PREFIXES = ("backend/", "scripts/", "tools/")
EXCLUDED_PARTS = {".govc", ".venv", "node_modules", "__pycache__"}


def _changed_paths() -> list[str]:
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo_root,
        text=True,
        capture_output=True,
        check=False,
    )
    paths: list[str] = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1].strip()
        paths.append(path)
    return sorted(set(paths))


def run_trace_check(output_path: Path | None = None) -> dict[str, Any]:
    changed = _changed_paths()
    missing: list[str] = []
    for rel in changed:
        if not rel.startswith(SCAN_PREFIXES):
            continue
        if any(part in EXCLUDED_PARTS for part in Path(rel).parts):
            continue
        if any(part.endswith(".egg-info") for part in Path(rel).parts):
            continue
        abs_path = repo_root / rel
        if not abs_path.exists() or not abs_path.is_file():
            continue
        try:
            content = abs_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if TRACE_MARKER not in content:
            missing.append(rel)

    report = {
        "status": "PASS" if not missing else "FAIL",
        "missing_trace_files": missing,
        "checked_changed_files": changed,
    }
    if output_path is not None:
        output_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report
