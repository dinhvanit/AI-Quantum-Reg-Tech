"""Unit tests must not connect to the real Postgres/Neon instance from local env files."""

import os

# Empty string (rather than unset) explicitly disables DB mode even if DATABASE_URL is present.
os.environ["MARKET_DATABASE_URL"] = ""
