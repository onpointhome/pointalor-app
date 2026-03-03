from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from govc_config import allowed_verify_command, repo_root, vault_path

# TRACE: ARCH-004
# TRACE: DEC-001


def _read_if_exists(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def run_drift_check(output_path: Path | None = None) -> dict[str, Any]:
    readme = _read_if_exists(repo_root / "README.md")
    tracked_hook = _read_if_exists(repo_root / ".githooks" / "pre-push")
    legacy_hook = _read_if_exists(repo_root / ".git" / "hooks" / "pre-push")
    pre_push = tracked_hook or legacy_hook
    workflow_doc = vault_path / "03_Architecture" / "ARCH-004_AI_WORKFLOW_MODEL_B.md"

    checks = {
        "verify_script_exists": (repo_root / "scripts" / "verify_all.sh").exists(),
        "readme_mentions_verify_all": "./scripts/verify_all.sh" in readme,
        "govc_config_allowlist_verify_all": allowed_verify_command == "./scripts/verify_all.sh",
        "pre_push_mentions_verify_all": "./scripts/verify_all.sh" in pre_push,
        "tracked_hook_exists": (repo_root / ".githooks" / "pre-push").exists(),
        "arch_004_exists": workflow_doc.exists(),
    }
    critical_missing = [name for name, ok in checks.items() if not ok]
    report: dict[str, Any] = {
        "status": "PASS" if not critical_missing else "FAIL",
        "checks": checks,
        "critical_missing": critical_missing,
    }
    if output_path is not None:
        output_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return report
