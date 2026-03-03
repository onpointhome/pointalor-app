# Pointalor App Scaffold

Phase 1 scaffold for backend, frontend, and local infrastructure.

## Start Postgres

```bash
cd infra
docker compose up -d
```

## Run Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
uvicorn app.main:app --reload --port 8000
```

## Run Frontend

```bash
cd frontend
npm install
npm run dev
```

## Setup

```bash
./scripts/setup_hooks.sh   # configures git core.hooksPath → .githooks/
```

## Development Workflow

- Always start with a SPEC before implementation.
- Always run `./scripts/verify_all.sh` before commit.
- `pre-push` blocks pushes if verification fails.
- No binding document changes without an approved DEC.

### Break-Glass Bypass

Verification bypass requires an explicit reason:

```bash
SKIP_VERIFY=1 SKIP_VERIFY_REASON="reason here" git push
```
