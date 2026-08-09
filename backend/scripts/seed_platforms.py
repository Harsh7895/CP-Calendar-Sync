"""One-time/idempotent seed of the `platforms` table.

Run inside the backend container or venv:
    python -m scripts.seed_platforms
"""

import asyncio

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.platform import Platform

PLATFORMS = [
    ("codeforces", "Codeforces", True),
    ("leetcode", "LeetCode", True),
    ("atcoder", "AtCoder", False),  # roadmap - see Plan.txt V1.3
    ("codechef", "CodeChef", False),  # roadmap - see Plan.txt V1.3
]


async def seed() -> None:
    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(Platform.key))
        existing_keys = {row[0] for row in existing.all()}

        for key, name, is_active in PLATFORMS:
            if key not in existing_keys:
                db.add(Platform(key=key, name=name, is_active=is_active))
                print(f"seeded platform: {key}")
        await db.commit()


if __name__ == "__main__":
    asyncio.run(seed())
