"""Runtime configuration read from environment variables.

A frozen dataclass is enough here; it avoids adding pydantic-settings
as an extra dependency.
"""

import os
from dataclasses import dataclass
from functools import lru_cache

DEFAULT_DATABASE_URL = "postgresql+psycopg://loglens:loglens@localhost:5432/loglens"


@dataclass(frozen=True)
class Settings:
    database_url: str


@lru_cache
def get_settings() -> Settings:
    # Cached so every caller sees the same values for the process lifetime.
    return Settings(database_url=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL))
