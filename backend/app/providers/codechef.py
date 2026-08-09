import logging

from app.providers.base import ContestProvider, NormalizedContest

logger = logging.getLogger(__name__)


class CodeChefProvider(ContestProvider):
    """Roadmap item (see Plan.txt V1.3) - not enabled by default.

    CodeChef exposes an unofficial API at https://www.codechef.com/api/list/contests/all
    A real implementation should follow the same NormalizedContest mapping as
    CodeforcesProvider once verified against the live response shape.
    """

    platform_key = "codechef"
    platform_name = "CodeChef"

    def fetch_upcoming(self) -> list[NormalizedContest]:
        logger.info("CodeChefProvider.fetch_upcoming called but not yet implemented (roadmap item).")
        return []
