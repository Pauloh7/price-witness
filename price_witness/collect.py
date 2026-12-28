"""Finds products in the stores' sitemaps and reads the tracked ones."""

import random
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from html import unescape

from price_witness.fetch import Client, RobotsDenied
from price_witness.models import InStoreOnly, LayoutChanged, Offer, Verdict
from price_witness.stores import Store

LOC = re.compile(r"<loc>\s*(?:<!\[CDATA\[)?\s*([^<\]\s]+)")
# A store that refuses is left alone: insisting only makes the refusal last longer.
REFUSALS = 2


@dataclass(frozen=True)
class Result:
    url: str
    verdict: Verdict
    offers: list[Offer] = field(default_factory=list)
    status: int | None = None
    protection: str | None = None
    present: tuple[str, ...] = ()
    reason: str | None = None
    # What the store sent, only when it could not be read.
    html: str = field(default="", repr=False)


def product_urls(client: Client, store: Store, files: int, rng: random.Random) -> list[str]:
    """Product addresses from up to `files` product sitemaps, drawn at random."""
    listed = [unescape(x) for x in LOC.findall(client.sitemap(store.sitemap))]
    if store.children:
        children = [x for x in listed if store.children.search(x)]
        if not children:
            raise LayoutChanged(f"{store.host}: the sitemap index lists no product file")
        chosen = rng.sample(children, min(files, len(children)))
        listed = [unescape(x) for child in chosen for x in LOC.findall(client.sitemap(child))]
    urls = [x for x in listed if store.product_url.search(x)]
    if not urls:
        raise LayoutChanged(f"{store.host}: the product sitemaps list no product")
    return urls


def read_page(client: Client, store: Store, url: str) -> Result:
    try:
        page = client.page(url)
    except RobotsDenied as error:
        return Result(url, Verdict.FETCH_ERROR, reason=f"robots.txt: {error}")
    seen = page.diagnosis
    if seen.verdict is not Verdict.OK:
        return Result(url, seen.verdict, [], page.status, seen.acted, seen.present, seen.evidence, page.text)
    try:
        offers = store.read(page.text)
    except InStoreOnly as error:
        return Result(url, Verdict.IN_STORE_ONLY, [], page.status, None, seen.present, str(error))
    except LayoutChanged as error:
        return Result(url, Verdict.LAYOUT_CHANGED, [], page.status, None, seen.present, str(error), page.text)
    return Result(url, Verdict.OK, offers, page.status, None, seen.present)


def collect(client: Client, store: Store, urls: list[str]) -> Iterator[Result]:
    refused = 0
    for url in urls:
        result = read_page(client, store, url)
        yield result
        refused = refused + 1 if result.verdict in (Verdict.BLOCKED, Verdict.CHALLENGE) else 0
        if refused == REFUSALS:
            return
