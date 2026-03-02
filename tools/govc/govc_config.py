from __future__ import annotations

from pathlib import Path

# TRACE: ARCH-004
# TRACE: DEC-001
allowed_verify_command = "./scripts/verify_all.sh"

_GOVC_ROOT = Path(__file__).resolve().parent
repo_root = _GOVC_ROOT.parent.parent
vault_path = (repo_root.parent / "pointalor-vault").resolve()
run_root = (repo_root / ".govc" / "runs").resolve()
registry_root = (repo_root / ".govc" / "registry").resolve()
cache_root = (repo_root / ".govc" / "cache").resolve()


def ensure_govc_dirs() -> None:
    run_root.mkdir(parents=True, exist_ok=True)
    registry_root.mkdir(parents=True, exist_ok=True)
    cache_root.mkdir(parents=True, exist_ok=True)
