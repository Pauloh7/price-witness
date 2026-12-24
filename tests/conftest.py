import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
# `pages` were saved from the stores and cut down. `built` were typed by hand from what the browser showed, and some
# sold-out ones were never seen: they prove that the reader is consistent, not that it reads the store.
PAGES = {p.stem: p.read_text("utf-8") for kind in ("pages", "built") for p in sorted((DATA / kind).glob("*.html"))}
BLOCKS = {p.stem: json.loads(p.read_text("utf-8")) for p in sorted((DATA / "blocks").glob("*.json"))}


def store_of(page: str) -> str:
    return page.split("-")[0]
