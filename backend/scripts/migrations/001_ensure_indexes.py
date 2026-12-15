"""Versioned migration: ensure production indexes.

Usage:
  cd backend && python -m scripts.migrations.001_ensure_indexes
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.core.database import close_db, connect_db
from app.models.indexes import ensure_indexes


async def main() -> None:
    db = await connect_db()
    await ensure_indexes(db)
    await close_db()
    print("Migration 001 complete: indexes ensured")


if __name__ == "__main__":
    asyncio.run(main())
