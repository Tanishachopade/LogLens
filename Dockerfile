# One image for every Python service (api now; evaluator later) so they
# always run the same code and dependency versions.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Dependencies come from pyproject.toml only, so there is one list to maintain.
COPY pyproject.toml alembic.ini ./
COPY loglens ./loglens
RUN pip install --no-cache-dir .

EXPOSE 8000
