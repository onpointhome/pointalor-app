from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
import subprocess
from typing import Any

import typer

from bundle import create_run_dir, write_manifest, write_text
from binding_registry import rebuild_registry
from drift_check import run_drift_check
from govc_config import cache_root, ensure_govc_dirs, registry_root, repo_root, vault_path
from retrieve import retrieve_context
from trace_check import run_trace_check
from verify import run_verify

# TRACE: ARCH-004
# TRACE: DEC-001

app = typer.Typer(help="Governance compiler v0")
registry_app = typer.Typer(help="Binding registry operations.")
app.add_typer(registry_app, name="registry")


def _build_spec(intent: str, bindings: list[dict[str, str]]) -> str:
    binding_lines = []
    for block in bindings:
        binding_lines.append(f"- `{block['file']}` :: `{block['section']}`")
    binding_text = "\n".join(binding_lines) if binding_lines else "- None retrieved"
    return (
        "# SPEC\n\n"
        "## Intent\n"
        f"{intent}\n\n"
        "## Constraints\n"
        f"{binding_text}\n\n"
        "## Assumptions\n"
        "- Changes are meta-tooling only.\n"
        "- Verification gate remains `./scripts/verify_all.sh`.\n\n"
        "## Risks\n"
        "- Retrieved context may miss edge governance constraints.\n"
        "- Manual patch step may diverge from plan if not reviewed.\n\n"
        "## Definition of Done\n"
        "- Run bundle contains spec, plan, patch placeholder, references, verify log, and manifest.\n"
        "- Verify status is recorded and enforced.\n"
    )


def _build_plan() -> str:
    return (
        "# PLAN\n\n"
        "## Steps\n"
        "1. Retrieve binding-first governance context.\n"
        "2. Prepare deterministic run artifact bundle.\n"
        "3. Apply or stage patch manually (if required).\n"
        "4. Execute `./scripts/verify_all.sh`.\n"
        "5. Record verify result and review artifacts.\n\n"
        "## Files Expected To Change\n"
        "- TBD (human-in-the-loop patching in v0)\n\n"
        "## Verification\n"
        "- `./scripts/verify_all.sh`\n"
    )


def _build_references(bindings: list[dict[str, str]], chunks: list[dict[str, str | float]]) -> str:
    lines = ["# References", "", "## Binding Blocks"]
    if not bindings:
        lines.append("- None")
    else:
        for block in bindings:
            text = " ".join(block["binding_text"].split())
            if len(text) > 200:
                text = text[:200] + "..."
            lines.append(f"- `{block['file']}` :: `{block['section']}`")
            lines.append(f"  - {text}")

    lines.extend(["", "## Retrieved Chunks"])
    if not chunks:
        lines.append("- None")
    else:
        for chunk in chunks:
            text = " ".join(str(chunk["text"]).split())
            if len(text) > 200:
                text = text[:200] + "..."
            lines.append(
                f"- `{chunk['file']}` :: `{chunk['heading']}` "
                f"(score={float(chunk['score']):.4f})"
            )
            lines.append(f"  - {text}")
    return "\n".join(lines) + "\n"


def _git_status_porcelain() -> str:
    proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=repo_root,
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.stdout.strip()


def _git_head_hash(path: Path) -> str:
    proc = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=path,
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.stdout.strip() or "UNKNOWN"


def _load_registry(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"entries": []}
    return json.loads(path.read_text(encoding="utf-8"))


def _binding_hash_map(payload: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for entry in payload.get("entries", []):
        key = f"{entry.get('doc_id')}::{entry.get('file_path')}::{entry.get('section_heading')}"
        out[key] = str(entry.get("binding_hash"))
    return out


def _binding_changes(previous: dict[str, Any], current: dict[str, Any]) -> list[dict[str, str]]:
    prev_map = _binding_hash_map(previous)
    curr_map = _binding_hash_map(current)
    keys = sorted(set(prev_map) | set(curr_map))
    changes: list[dict[str, str]] = []
    for key in keys:
        old = prev_map.get(key, "")
        new = curr_map.get(key, "")
        if old != new:
            changes.append({"binding_key": key, "old_hash": old, "new_hash": new})
    return changes


def _build_dec_draft(changes: list[dict[str, str]]) -> str:
    lines = [
        "# DEC Draft: Binding Change Review",
        "",
        "## Summary",
        "Binding blocks changed and require DEC approval plus explicit human approval.",
        "",
        "## Changed Bindings",
    ]
    for item in changes:
        lines.append(f"- `{item['binding_key']}`")
        lines.append(f"  - old: `{item['old_hash'] or 'MISSING'}`")
        lines.append(f"  - new: `{item['new_hash'] or 'MISSING'}`")
    lines.extend(
        [
            "",
            "## Approval Required",
            "- Create or update DEC documenting rationale.",
            "- Obtain explicit human approval before enforcement.",
        ]
    )
    return "\n".join(lines) + "\n"


def _write_standard_bundle_files(
    run_dir: Path,
    spec_md: str,
    plan_md: str,
    patch_md: str,
    references_md: str,
    git_status: str,
    bindings_snapshot: dict[str, Any],
    drift_report: dict[str, Any],
    missing_trace: dict[str, Any],
) -> None:
    write_text(run_dir / "spec.md", spec_md)
    write_text(run_dir / "plan.md", plan_md)
    write_text(run_dir / "references.md", references_md)
    write_text(run_dir / "patch.diff", patch_md)
    write_text(run_dir / "git_status.txt", git_status + ("\n" if git_status else ""))
    write_text(run_dir / "bindings_snapshot.json", json.dumps(bindings_snapshot, indent=2, sort_keys=True))
    write_text(run_dir / "drift_report.json", json.dumps(drift_report, indent=2, sort_keys=True))
    write_text(run_dir / "missing_trace.json", json.dumps(missing_trace, indent=2, sort_keys=True))


def _enforce_bypass_reason(flag_name: str, flag_value: bool, reason: str) -> None:
    if flag_value and not reason.strip():
        typer.echo(
            f"GOVERNANCE ERROR: {flag_name} requires --reason "
            f"(break-glass attribution).",
            err=True,
        )
        raise typer.Exit(code=99)


@app.command()
def run(
    intent: str = typer.Argument(..., help="Natural language intent."),
    k: int = typer.Option(8, "--k", help="Top-k retrieval count."),
    binding_first: bool = typer.Option(True, "--binding-first/--no-binding-first"),
    allow_binding_change: bool = typer.Option(False, "--allow-binding-change"),
    allow_unsafe: bool = typer.Option(False, "--allow-unsafe"),
    no_verify: bool = typer.Option(False, "--no-verify"),
    reason: str = typer.Option("", "--reason", help="Required when using any bypass flag."),
) -> None:
    _enforce_bypass_reason("--no-verify", no_verify, reason)
    _enforce_bypass_reason("--allow-unsafe", allow_unsafe, reason)
    _enforce_bypass_reason("--allow-binding-change", allow_binding_change, reason)

    ensure_govc_dirs()
    run_id, run_dir = create_run_dir(intent)
    now = datetime.now().isoformat(timespec="seconds")
    git_status = _git_status_porcelain()

    retrieval = retrieve_context(intent, top_k=k, binding_first=binding_first)
    spec_md = _build_spec(intent, retrieval.binding_blocks)
    plan_md = _build_plan()
    references_md = _build_references(retrieval.binding_blocks, retrieval.retrieved_chunks)
    patch_md = "PATCH REQUIRED - apply changes manually then re-run govc verify.\n"

    previous_registry = _load_registry(registry_root / "bindings.json")
    registry_path = rebuild_registry()
    current_registry = _load_registry(registry_path)
    write_text(cache_root / "last_bindings_snapshot.json", json.dumps(current_registry, indent=2, sort_keys=True))
    binding_changes = _binding_changes(previous_registry, current_registry)
    drift_report = run_drift_check(run_dir / "drift_report.json")
    missing_trace = run_trace_check(run_dir / "missing_trace.json")

    if binding_changes and allow_binding_change:
        write_text(run_dir / "dec_draft.md", _build_dec_draft(binding_changes))

    _write_standard_bundle_files(
        run_dir=run_dir,
        spec_md=spec_md,
        plan_md=plan_md,
        patch_md=patch_md,
        references_md=references_md,
        git_status=git_status,
        bindings_snapshot=current_registry,
        drift_report=drift_report,
        missing_trace=missing_trace,
    )

    verify_duration = 0.0
    if no_verify:
        write_text(run_dir / "verify.log", "VERIFY SKIPPED: --no-verify was explicitly set.\n")
        verify_exit_code = 0
        verify_status = "SKIPPED"
    else:
        verify_exit_code, verify_status, verify_duration = run_verify(run_dir / "verify.log")

    enforced_errors: list[str] = []
    if binding_changes and not allow_binding_change:
        enforced_errors.append("Binding registry changed without --allow-binding-change.")
    if missing_trace.get("status") == "FAIL" and not allow_unsafe:
        enforced_errors.append("Missing TRACE tags in changed governance-sensitive files.")
    if drift_report.get("status") == "FAIL":
        enforced_errors.append("Critical governance drift detected.")

    if enforced_errors:
        if verify_exit_code == 0:
            verify_exit_code = 99
        verify_status = "FAIL"
        with (run_dir / "verify.log").open("a", encoding="utf-8") as handle:
            handle.write("\nGovernance enforcement failures:\n")
            for err in enforced_errors:
                handle.write(f"- {err}\n")

    bypass_reasons: dict[str, str] = {}
    if no_verify:
        bypass_reasons["no_verify"] = reason
    if allow_unsafe:
        bypass_reasons["allow_unsafe"] = reason
    if allow_binding_change:
        bypass_reasons["allow_binding_change"] = reason

    app_git = _git_head_hash(repo_root)
    vault_git = _git_head_hash(vault_path)
    manifest = {
        "run_id": run_id,
        "timestamp": now,
        "intent": intent,
        "vault_path": str(vault_path),
        "retrieved_files": sorted({str(chunk["file"]) for chunk in retrieval.retrieved_chunks}),
        "binding_blocks": len(retrieval.binding_blocks),
        "verify_status": verify_status,
        "verify_exit_code": verify_exit_code,
        "verify_duration_seconds": round(verify_duration, 3),
        "repo_head_commit": app_git,
        "vault_head_commit": vault_git,
        "git_status_summary": git_status,
        "binding_change_count": len(binding_changes),
        "bypass_reasons": bypass_reasons,
        "notes": "PATCH REQUIRED - apply changes manually then rerun govc verify.",
    }
    write_manifest(run_dir / "manifest.json", manifest)

    typer.echo(str(run_dir))
    if verify_exit_code != 0:
        raise typer.Exit(code=verify_exit_code)


@app.command()
def verify(run_dir: Path = typer.Argument(..., help="Existing run directory path."), no_verify: bool = False) -> None:
    ensure_govc_dirs()
    run_dir = run_dir.resolve()
    if not run_dir.exists():
        typer.echo(f"Run directory not found: {run_dir}", err=True)
        raise typer.Exit(code=2)

    manifest_path = run_dir / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        manifest = {
            "run_id": run_dir.name,
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "intent": "",
            "vault_path": str(vault_path),
            "retrieved_files": [],
            "binding_blocks": 0,
            "notes": "Manifest created during verify subcommand.",
        }

    if no_verify:
        write_text(run_dir / "verify.log", "VERIFY SKIPPED: --no-verify was explicitly set.\n")
        verify_exit_code, verify_status, verify_duration = 0, "SKIPPED", 0.0
    else:
        verify_exit_code, verify_status, verify_duration = run_verify(run_dir / "verify.log")
    manifest["verify_status"] = verify_status
    manifest["verify_exit_code"] = verify_exit_code
    manifest["verify_duration_seconds"] = round(verify_duration, 3)
    manifest["git_status_summary"] = _git_status_porcelain()
    manifest["repo_head_commit"] = _git_head_hash(repo_root)
    manifest["vault_head_commit"] = _git_head_hash(vault_path)
    write_manifest(manifest_path, manifest)

    typer.echo(str(run_dir))
    if verify_exit_code != 0:
        raise typer.Exit(code=verify_exit_code)


@registry_app.command("rebuild")
def registry_rebuild() -> None:
    ensure_govc_dirs()
    out = rebuild_registry()
    typer.echo(str(out))


@app.command()
def drift() -> None:
    ensure_govc_dirs()
    out = cache_root / "drift_report.json"
    report = run_drift_check(out)
    typer.echo(str(out))
    if report.get("status") != "PASS":
        raise typer.Exit(code=3)


if __name__ == "__main__":
    app()
