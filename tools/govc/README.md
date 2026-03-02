# Governance Compiler v0

Deterministic orchestrator for `spec -> plan -> patch -> verify` with run artifacts.

## Install

```bash
cd tools/govc
pip install -e .
```

## Run

```bash
python govc.py run "Tighten verify_replay safety checks"
```

Optional flags:
- `--allow-binding-change`
- `--allow-unsafe`
- `--no-verify`

## Artifacts

Each run writes to:

```text
.govc/runs/<YYYYMMDD_HHMMSS>_<slug>/
```

Artifacts:
- `spec.md`
- `plan.md`
- `patch.diff`
- `references.md`
- `verify.log`
- `manifest.json`
- `git_status.txt`
- `bindings_snapshot.json`
- `drift_report.json`
- `missing_trace.json`
- `dec_draft.md` (when binding changes are allowed)

## Re-run Verify

```bash
python govc.py verify .govc/runs/<run_id>
```

## Registry and Drift

```bash
python govc.py registry rebuild
python govc.py drift
```
