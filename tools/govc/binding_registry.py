from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
from typing import Any

from govc_config import ensure_govc_dirs, registry_root, repo_root, vault_path

# TRACE: DOC-000
# TRACE: DEC-001

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
DOC_ID_RE = re.compile(r"(DOC|DEC|ARCH)-\d{3}")


def _doc_id_from_path(path: Path) -> str:
    match = DOC_ID_RE.search(path.name)
    return match.group(0) if match else path.stem.upper()


def _last_modified_commit(path: Path) -> str:
    proc = subprocess.run(
        ["git", "log", "-n", "1", "--format=%H", "--", str(path)],
        cwd=vault_path,
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.stdout.strip() or "UNKNOWN"


def _looks_binding(heading: str, body: str) -> bool:
    content = f"{heading}\n{body}".lower()
    return "binding block" in content or heading.lower().startswith("binding block")


def _sections(text: str) -> list[tuple[str, str]]:
    current_heading = "Document"
    current_lines: list[str] = []
    sections: list[tuple[str, str]] = []

    for line in text.splitlines():
        heading = HEADING_RE.match(line)
        if heading:
            if current_lines:
                sections.append((current_heading, "\n".join(current_lines).strip()))
            current_heading = heading.group(2).strip()
            current_lines = []
            continue
        current_lines.append(line)

    if current_lines:
        sections.append((current_heading, "\n".join(current_lines).strip()))
    return [(h, b) for h, b in sections if b]


def build_registry() -> dict[str, Any]:
    entries: list[dict[str, str]] = []
    files = sorted(vault_path.rglob("*.md"), key=lambda p: str(p.relative_to(vault_path)))
    for file_path in files:
        text = file_path.read_text(encoding="utf-8")
        doc_id = _doc_id_from_path(file_path)
        commit = _last_modified_commit(file_path)
        rel_path = str(file_path.relative_to(vault_path))
        for section, body in _sections(text):
            if not _looks_binding(section, body):
                continue
            normalized = body.strip()
            entries.append(
                {
                    "doc_id": doc_id,
                    "file_path": rel_path,
                    "section_heading": section,
                    "binding_text": normalized,
                    "binding_hash": hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
                    "last_modified_commit": commit,
                }
            )
    entries.sort(key=lambda e: (e["doc_id"], e["file_path"], e["section_heading"], e["binding_hash"]))
    vault_head = subprocess.run(
        ["git", "-C", str(vault_path), "rev-parse", "HEAD"],
        text=True, capture_output=True, check=False,
    ).stdout.strip() or "UNKNOWN"
    return {
        "vault_path": str(vault_path),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "vault_head_commit": vault_head,
        "entries": entries,
    }


def rebuild_registry() -> Path:
    ensure_govc_dirs()
    payload = build_registry()
    out = registry_root / "bindings.json"
    out.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return out
