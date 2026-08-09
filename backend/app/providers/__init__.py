from app.providers.base import ContestProvider, NormalizedContest
from app.providers.codeforces import CodeforcesProvider
from app.providers.leetcode import LeetcodeProvider
from app.providers.atcoder import AtCoderProvider
from app.providers.codechef import CodeChefProvider

PROVIDER_REGISTRY: dict[str, type[ContestProvider]] = {
    CodeforcesProvider.platform_key: CodeforcesProvider,
    LeetcodeProvider.platform_key: LeetcodeProvider,
    AtCoderProvider.platform_key: AtCoderProvider,
    CodeChefProvider.platform_key: CodeChefProvider,
}

__all__ = [
    "ContestProvider",
    "NormalizedContest",
    "CodeforcesProvider",
    "LeetcodeProvider",
    "AtCoderProvider",
    "CodeChefProvider",
    "PROVIDER_REGISTRY",
]
