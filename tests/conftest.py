import json
from pathlib import Path

DATA = Path(__file__).parent / "data"
PAGES = {p.stem: p.read_text("utf-8") for p in sorted((DATA / "pages").glob("*.html"))}
BLOCKS = {p.stem: json.loads(p.read_text("utf-8")) for p in sorted((DATA / "blocks").glob("*.json"))}


def store_of(page: str) -> str:
    return page.split("-")[0]
