import logging

from app.providers.base import ContestProvider, NormalizedContest

logger = logging.getLogger(__name__)


class AtCoderProvider(ContestProvider):
    """Roadmap item (see Plan.txt V1.3) - not enabled by default.

    AtCoder has no first-party contest API; a real implementation should
    parse https://atcoder.jp/contests/ or an established community mirror
    such as kenkoooo's AtCoder Problems API. Left as a stub so the provider
    registry and sync engine already support adding this platform without
    further schema changes.
    """

    platform_key = "atcoder"
    platform_name = "AtCoder"

    def fetch_upcoming(self) -> list[NormalizedContest]:
        logger.info("AtCoderProvider.fetch_upcoming called but not yet implemented (roadmap item).")
        return []
