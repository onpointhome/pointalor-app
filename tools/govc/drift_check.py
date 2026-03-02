from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from govc_config import allowed_verify_command, repo_root, vault_path

# TRACE: ARCH-004
# TRACE: DEC-001


def run_drift_check(output_path: Path | None = None) -> dict[str, Any]:
    readme = (repo_root / "README.md").read_text(encoding="utf-8") if (repo_root / "README.md").exists() else ""
    pre_push = (
        (repo_root / ".git" / "hooks" / "pre-push").read_text(encoding="utf-8")
        if (repo_root / ".git" / "hooks" / "pre-push").exists()
        else ""
    )
    workflow_doc = vault_path / "03_Architecture" / "ARCH-004_AI_WORKFLOW_MODEL_B.md"

    checks = {
        "verify_script_exists": (repo_root / "scripts" / "verify_all.sh").exists(),
        "readme_mentions_verify_all": "./scripts/verify_all.sh" in readme,
        "govc_config_allowlist_verify_all": allowed_verify_command == "./scripts/verify_all.sh",
        "pre_push_mentions_verify_all": "./scripts/verify_all.sh" in pre_push,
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
