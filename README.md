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
