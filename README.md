# LogLens

Single-node log ingestion, search and alerting service (portfolio project).
Scope and phases: [`docs/SPEC.md`](docs/SPEC.md). Design decisions:
[`docs/design.md`](docs/design.md).

**Status:** Phase 1 (skeleton): FastAPI with `/health`, Alembic baseline,
Docker Compose (`db`, `api`), CI.

## Run with Docker Compose
```bash
docker compose up -d --build
```
```bash
curl localhost:8000/health
```

## Run locally
Requires Python 3.12 and a PostgreSQL 16 reachable at `DATABASE_URL`
(default `postgresql+psycopg://loglens:loglens@localhost:5432/loglens`; the
Compose `db` service matches it).
```bash
python3.12 -m venv .venv && . .venv/bin/activate
```
```bash
pip install -e ".[dev]"
```
```bash
alembic upgrade head
```
```bash
uvicorn loglens.api.main:app --reload
```

## Checks
```bash
ruff check . && ruff format --check . && pytest -q
```
