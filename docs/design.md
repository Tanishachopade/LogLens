# LogLens — Design decisions

Each entry records what was chosen, the alternatives considered, and why.
Entries are added as phases land; see `SPEC.md` for scope.

## Phase 1 — Skeleton

### D1. Configuration via a plain dataclass reading environment variables
- **Chosen:** `loglens/config.py` builds a frozen `Settings` dataclass from
  `os.environ`, cached with `lru_cache`.
- **Alternatives:** `pydantic-settings`; a `.env` loader such as
  `python-dotenv`.
- **Why:** both alternatives are extra dependencies not in the agreed stack.
  The configuration is a handful of strings, so `os.environ` is enough. Docker
  Compose and CI already inject environment variables.

### D2. Engine created lazily, one SQLAlchemy session per request
- **Chosen:** `get_engine()` builds the engine on first use; `get_session()` is
  a FastAPI dependency that yields a session and always closes it.
  `pool_pre_ping=True` is enabled.
- **Alternatives:** create the engine at import time; a global session.
- **Why:** lazy creation lets tests set `DATABASE_URL` before any connection.
  Because the session is a dependency, a test can replace it (the 503 health
  test does this). `pool_pre_ping` costs one cheap round trip per checkout. In
  return the API recovers on its own after a database restart: this was checked
  manually by stopping and starting the `db` container.

### D3. `/health` checks the database
- **Chosen:** `/health` runs `SELECT 1` and returns 200 `{"status": "ok"}` or
  503 `{"status": "degraded", "database": "unreachable"}`.
- **Alternatives:** a liveness-only endpoint that always returns 200.
- **Why:** the API cannot do anything useful without Postgres, so "healthy"
  should mean "can reach the database". The 503 lets Docker or a load
  balancer act on it.

### D4. Synchronous FastAPI handlers with psycopg 3
- **Chosen:** plain `def` endpoints with a synchronous SQLAlchemy engine on the
  `postgresql+psycopg` driver.
- **Alternatives:** `async def` with SQLAlchemy's asyncio extension.
- **Why:** FastAPI runs sync endpoints in a thread pool, which is fine for a
  single-node service. Sync code is simpler to read, test and explain. It also
  keeps the API, the evaluator and the benchmarks on the same code path. This
  may be revisited in Phase 5 if measurements show the thread pool is the
  bottleneck.

### D5. Hand-written Alembic migrations, empty baseline revision
- **Chosen:** Alembic with `target_metadata = None` and hand-written
  revisions. Revision `0001` is empty.
- **Alternatives:** autogenerate from ORM models; raw SQL files.
- **Why:** the project adds indexes one at a time and benchmarks each one.
  Writing each migration by hand makes every schema change a deliberate,
  reviewable step. An empty baseline proves the tooling works in Docker and CI
  before any schema exists. CI runs `upgrade → downgrade → upgrade` so every
  migration is shown to be reversible.

### D6. API container runs migrations on start
- **Chosen:** the `api` service runs `alembic upgrade head && uvicorn ...`.
- **Alternatives:** a separate one-shot `migrate` service; running migrations
  by hand.
- **Why:** a `migrate` service would add a fifth Compose service, outside the
  agreed four. With a single API instance, migrating on start is safe and
  keeps the code and schema in step. If several API replicas ever existed,
  they would race on migrations. That is out of scope (single node).

### D7. Tests use a real PostgreSQL, not SQLite
- **Chosen:** tests connect to `DATABASE_URL`: the CI service container, or a
  local Postgres / the Compose `db`.
- **Alternatives:** SQLite in memory; mocks.
- **Why:** later features depend on Postgres-only behaviour (jsonb, tsvector,
  advisory locks, `COPY`). Testing on SQLite would test a different system.

### D8. One Docker image for all Python services
- **Chosen:** a single `Dockerfile` that installs the package from
  `pyproject.toml`. The evaluator will reuse it with a different command.
- **Alternatives:** one Dockerfile per service; a separate dependency layer
  for caching.
- **Why:** one image means every service runs identical code and versions.
  Installing straight from `pyproject.toml` keeps a single dependency list.
  The cost is slower rebuilds, which is acceptable at this size.

### D9. Lint and format with ruff, including annotation rules
- **Chosen:** ruff rules `E, F, I, UP, B, ANN` and `ruff format`. CI fails on
  either.
- **Why:** `ANN` enforces the "type hints everywhere" rule automatically
  instead of relying on review.

### D10. Cap `opentelemetry-api` below 1.46
- **Chosen:** `opentelemetry-api<1.46` in `pyproject.toml`.
- **Context:** FastAPI 0.165.1 depends on `opentelemetry-api`. Version 1.46.0
  was released between the local setup and the first CI run. It changed
  `get_logger()`, so FastAPI raises a `TypeError` on every request. The first CI
  run failed for this reason. Installing 1.46.0 locally reproduced the failure.
- **Alternatives:** upgrade FastAPI (no newer release exists); pin every
  package with a lock file.
- **Why:** a one-line cap on a package FastAPI already installs is the smallest
  fix. Remove it when a FastAPI release supports 1.46+. A full lock file
  would prevent this whole class of surprise. It would need a new tool, so it
  has not been added.
