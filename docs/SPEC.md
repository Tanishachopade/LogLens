# LogLens — Specification

LogLens is a single-node log ingestion, search and alerting service, built as a
portfolio project. This file is the fixed scope. Anything not listed here is out
of scope unless the spec is explicitly amended.

## Working rules
- Stay strictly within the scope below. Do not add features, services or
  dependencies that are not listed. Ask before adding any dependency.
- Stack: Python 3.12, FastAPI, Uvicorn, Pydantic v2, PostgreSQL 16,
  SQLAlchemy 2 + Alembic, psycopg 3, httpx, Streamlit + Plotly, pytest, ruff.
  Docker Compose services: api, db, evaluator, dashboard. GitHub Actions CI with
  a Postgres service container.
- Type hints everywhere, small functions, comments that explain why, not what.
- Write tests together with each feature. Run pytest and ruff and fix failures
  before a phase is done.
- NEVER invent benchmark numbers. Every number in docs must come from a real run
  of a script in `bench/`, with the raw output saved in the repo.
- Commit after each phase with a clear message.
- Keep `docs/design.md` updated: for each key decision, record what was chosen,
  the alternatives, and why.
- Work in small phases and stop for review after each one.

## Features (fixed scope)
- **F1 Service registration and API keys**: admin creates a service and gets a
  key once; keys stored as SHA-256 hashes; `X-API-Key` header; admin key from an
  env var.
- **F2 Ingestion**: `POST /logs` (one event) and `POST /logs/batch` (max 1,000
  events, validated all-or-nothing). Event: `ts` (optional, default now),
  `level` (DEBUG, INFO, WARN, ERROR), `message` (max 8 KB), `trace_id`
  (optional), `attributes` (optional JSON object). Service name comes from the
  API key, not the body. Reject bodies over 1 MB (413), timestamps more than 24h
  in the future (422). Return 202 with the accepted count.
- **F3 Search**: `GET /logs` with filters `level` (one or more), `from`, `to`,
  `q` (full text), `trace_id`. Order by `ts desc, id desc`. Keyset pagination
  with an opaque cursor encoding the last `(ts, id)`; default limit 50, max 500.
  A service key sees only its own logs.
- **F4 Stats**: `GET /stats/timeseries` with `service`, `level`, `from`, `to`,
  `bucket` (1m, 5m, 1h) returning counts per bucket.
- **F5 Alert rules**: `POST`/`GET /rules`, `PATCH` (enable or disable) and
  `DELETE /rules/{id}`, admin only. Fields: service, level, keyword (optional),
  threshold, window_seconds, cooldown_seconds, webhook_url (optional), enabled.
- **F6 Evaluator**: separate process, runs every 30 seconds. For each enabled
  rule, count matching logs in the last `window_seconds`. If
  `count >= threshold` and the last alert was older than `cooldown_seconds`,
  insert an `alert_event`. Use a PostgreSQL advisory lock so only one evaluator
  runs at a time.
- **F7 Webhooks**: on alert, POST to `webhook_url` with a 3-second timeout and up
  to 3 attempts with backoff; record `delivery_status` (PENDING, DELIVERED,
  FAILED, NONE) and attempts. `GET /alerts` lists events newest first (admin).
- **F8 Retention**: daily job in the evaluator process deleting logs older than a
  configurable number of days, in chunks of 10,000 rows.
- **F9 Dashboard** (Streamlit, talks only to the API): search with filters,
  errors-per-minute chart, alerts list, rules form.
- **F10 Log generator CLI**: seeded, configurable services, rate and duration,
  with error bursts, sending batches through the API.
- **F11** `GET /health` and `GET /metrics` (simple JSON counters: total
  ingested, ingest rate over the last minute).
- **F12 Benchmark suite** in `bench/` (see below).

### Out of scope
Kafka or queues, Redis, user accounts or login, log parsing, email or Slack
alerts, Elasticsearch, multi-tenancy UI, partitioning (stretch only, and only if
explicitly requested).

## Data model
```
services(id, name unique, created_at)
api_keys(id, service_id FK, key_hash unique, revoked, created_at)
logs(id bigserial PK, ts timestamptz, service text, level text with CHECK,
     message text, trace_id text null, attributes jsonb default '{}', created_at)
alert_rules(id, service, level, keyword null, threshold, window_seconds,
            cooldown_seconds, webhook_url null, enabled, created_at)
alert_events(id, rule_id FK, fired_at, observed_count, window_start, window_end,
             delivery_status, delivery_attempts)
```
Initial migrations create `logs` with ONLY the primary key. Indexes are added
later, one at a time, during benchmarking:
1. `(service, ts DESC)`
2. `(service, level, ts DESC)`
3. a generated `tsvector` column with a GIN index
4. a partial index on `trace_id` where not null
5. optionally BRIN on `ts` for comparison

## Benchmarks (`bench/`)
Seeded datasets of 100k, 1M and 5M rows. Warm up, run each measurement at least
30 times, report p50 and p95, save `EXPLAIN (ANALYZE, BUFFERS)` before and after
each index, record machine specs and PostgreSQL version.
- **E1 ingestion**: one INSERT per request vs batched executemany vs COPY, at
  concurrency 1 and 4 (events/sec).
- **E2 search filters**: no index vs `(service, ts DESC)` vs
  `(service, level, ts DESC)` at 1M and 5M rows.
- **E3 pagination**: OFFSET vs keyset at depths 10, 100,000 and 1,000,000.
- **E4 text search**: ILIKE vs tsvector with GIN (latency and index size).
- **E5 alert window count query** with and without the composite index at 5M
  rows.

## Tests
- Unit: validation, cursor encode/decode, rule evaluation with a fake clock.
- API: auth success and failure, revoked key, cross-service access denied, size
  limits.
- Ingestion: an invalid event rejects the whole batch; parallel batches produce
  the exact expected row count.
- Search: every filter, and pagination with no duplicates or gaps including
  identical timestamps.
- Alerts: threshold boundary, window boundary, cooldown, webhook failure with
  retries, two evaluators with one advisory lock.
- Retention test.
- CI runs everything.

## Repository layout
```
loglens/api, loglens/db, loglens/evaluator, loglens/generator
dashboard/
bench/
tests/
docs/ (SPEC.md, design.md, results.md)
docker-compose.yml
.github/workflows/ci.yml
README.md
```

## Phases (stop for review after each one)
1. **Skeleton**: repo, Docker Compose with Postgres, FastAPI with `/health`,
   Alembic baseline, CI.
2. **Schema and auth**: all tables (no extra indexes), admin endpoints, API key
   auth, tests.
3. **Ingestion**: `/logs` and `/logs/batch` with validation and limits, tests.
4. **Generator, search and stats**: the generator CLI, `GET /logs` with keyset
   pagination, stats, `/metrics`, tests.
5. **Benchmarks**: dataset loader and harness, record baselines, add indexes one
   at a time, implement the COPY ingestion path, run E1 to E5 and save raw
   results. Fill `results.md` only with measured numbers.
6. **Alerts**: rules, evaluator with advisory lock and cooldown, webhook retries,
   retention, tests.
7. **Dashboard and docs**: Streamlit app, README with a Mermaid architecture
   diagram, final `design.md`, `results.md`, and a short demo script.
