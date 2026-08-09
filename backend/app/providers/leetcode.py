import logging
from datetime import datetime, timezone

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.providers.base import ContestProvider, NormalizedContest

logger = logging.getLogger(__name__)

# NOTE: LeetCode does not publish a stable, documented public contest API.
# This hits an unofficial endpoint used by leetcode.com's own frontend. It is
# NOT guaranteed to remain stable - per Plan.txt this provider is expected to
# be the most fragile piece of the system. Failures here are caught and
# logged rather than allowed to break the overall sync run for other
# platforms (see ContestSyncService).
LEETCODE_CONTEST_LIST_URL = "https://leetcode.com/contest/api/list/"


class LeetcodeProvider(ContestProvider):
    platform_key = "leetcode"
    platform_name = "LeetCode"

    @retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=2, max=8))
    def fetch_upcoming(self) -> list[NormalizedContest]:
        try:
            response = httpx.get(
                LEETCODE_CONTEST_LIST_URL,
                timeout=15,
                headers={"User-Agent": "cp-calendar-sync/1.0"},
            )
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("leetcode.fetch_upcoming failed, unofficial endpoint may have changed: %s", exc)
            return []

        contests: list[NormalizedContest] = []
        for item in payload.get("contests", []):
            if not item.get("start_time"):
                continue

            start_time = datetime.fromtimestamp(item["start_time"], tz=timezone.utc)
            if start_time <= datetime.now(timezone.utc):
                continue  # already started/finished

            title = item.get("title", "")
            title_slug = item.get("title_slug", "")
            duration_seconds = item.get("duration", 5400)

            contests.append(
                NormalizedContest(
                    external_id=str(item.get("id") or title_slug),
                    name=title,
                    url=f"https://leetcode.com/contest/{title_slug}/" if title_slug else None,
                    start_time=start_time,
                    duration_seconds=duration_seconds,
                    contest_type="rated" if not item.get("is_virtual") else "unrated",
                    raw=item,
                )
            )
        return contests
