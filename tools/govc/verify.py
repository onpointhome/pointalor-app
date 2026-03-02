from __future__ import annotations

import subprocess
import time
from pathlib import Path

from govc_config import allowed_verify_command, repo_root

# TRACE: ARCH-004
# TRACE: DEC-001


def run_verify(verify_log_path: Path) -> tuple[int, str, float]:
    if allowed_verify_command != "./scripts/verify_all.sh":
        raise RuntimeError("Refusing to run verify: command is not allowlisted.")

    start = time.monotonic()
    proc = subprocess.run(
        [allowed_verify_command],
        cwd=repo_root,
        shell=True,
        text=True,
        capture_output=True,
    )
    duration = time.monotonic() - start
    combined = (proc.stdout or "") + (proc.stderr or "")
    verify_log_path.write_text(combined, encoding="utf-8")
    status = "PASS" if proc.returncode == 0 else "FAIL"
    return proc.returncode, status, duration
