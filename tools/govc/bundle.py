from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
import re
from typing import Any

# TRACE: ARCH-004
# TRACE: DEC-001
from govc_config import ensure_govc_dirs, run_root


def slugify(text: str, limit: int = 48) -> str:
    raw = re.sub(r"[^a-z0-9]+", "-", text.strip().lower()).strip("-")
    return (raw[:limit] or "run").strip("-")


def create_run_dir(intent: str) -> tuple[str, Path]:
    ensure_govc_dirs()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = f"{ts}_{slugify(intent)}"
    run_dir = run_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    return run_id, run_dir


def write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def write_manifest(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
