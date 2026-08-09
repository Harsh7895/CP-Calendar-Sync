import logging
from datetime import datetime, timezone

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.providers.base import ContestProvider, NormalizedContest

logger = logging.getLogger(__name__)

CODEFORCES_API_URL = "https://codeforces.com/api/contest.list"


class CodeforcesProvider(ContestProvider):
    """Codeforces has an official, stable, documented contest API.

    Reference: https://codeforces.com/apiHelp/methods#contest.list
    """

    platform_key = "codeforces"
    platform_name = "Codeforces"

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def fetch_upcoming(self) -> list[NormalizedContest]:
        response = httpx.get(CODEFORCES_API_URL, params={"gym": "false"}, timeout=15)
        response.raise_for_status()
        payload = response.json()

        if payload.get("status") != "OK":
            raise RuntimeError(f"Codeforces API returned non-OK status: {payload}")

        contests: list[NormalizedContest] = []
        for item in payload.get("result", []):
            if item.get("phase") != "BEFORE":
                continue  # only unstarted contests are "upcoming"

            start_seconds = item.get("startTimeSeconds")
            duration_seconds = item.get("durationSeconds", 0)
            if start_seconds is None:
                continue

            name = item.get("name", "")
            contest_type = self._infer_contest_type(name)

            contests.append(
                NormalizedContest(
                    external_id=str(item["id"]),
                    name=name,
                    url=f"https://codeforces.com/contests/{item['id']}",
                    start_time=datetime.fromtimestamp(start_seconds, tz=timezone.utc),
                    duration_seconds=duration_seconds,
                    contest_type=contest_type,
                    raw=item,
                )
            )
        return contests

    @staticmethod
    def _infer_contest_type(name: str) -> str:
        lowered = name.lower()
        if "educational" in lowered:
            return "educational"
        if "unrated" in lowered or "fools" in lowered:
            return "unrated"
        return "rated"
