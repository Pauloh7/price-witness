"""Suggests addresses that may be the same product in two stores.

The words in the address only choose what to read. Whether it is the same product is decided later, by the
barcode on both pages.
"""

import re
from collections import Counter, defaultdict
from urllib.parse import urlsplit


def words(url: str) -> frozenset[str]:
    """The words of the longest path segment, which is where stores put the product name."""
    slug = max(urlsplit(url).path.split("/"), key=len)
    return frozenset(w for w in re.split(r"[^a-z0-9]+", slug.lower()) if len(w) > 1)


def suggest(first: list[str], second: list[str], limit: int, minimum: float = 0.7) -> list[tuple[str, str]]:
    """The pairs with the most similar words (Jaccard), each address used once."""
    names = [words(u) for u in second]
    index = defaultdict(list)
    for i, name in enumerate(names):
        for word in name:
            index[word].append(i)
    common = max(50, len(second) // 50)
    scored = []
    for url in first:
        mine = words(url)
        shared = Counter(i for w in mine if len(index.get(w, ())) <= common for i in index.get(w, ()))
        for i, _ in shared.most_common(5):
            score = len(mine & names[i]) / len(mine | names[i])
            if score >= minimum and len(mine & names[i]) >= 3:
                scored.append((score, url, second[i]))
    pairs, used = [], set()
    for _, a, b in sorted(scored, reverse=True):
        if a not in used and b not in used:
            pairs.append((a, b))
            used |= {a, b}
    return pairs[:limit]
