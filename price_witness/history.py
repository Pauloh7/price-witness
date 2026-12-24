"""SQLite history. A failed reading is stored as a failure, never as a price or as sold out."""

import sqlite3
import unicodedata
from collections.abc import Iterable
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from price_witness.models import Offer, Verdict
from price_witness.radar import Visit

SCHEMA = """
CREATE TABLE IF NOT EXISTS product (
    store TEXT NOT NULL, url TEXT NOT NULL, added_at TEXT NOT NULL,
    PRIMARY KEY (store, url)
) STRICT;
CREATE TABLE IF NOT EXISTS reading (
    id INTEGER PRIMARY KEY, store TEXT NOT NULL, url TEXT NOT NULL, read_at TEXT NOT NULL,
    verdict TEXT NOT NULL, http_status INTEGER, protection TEXT, present TEXT NOT NULL, reason TEXT
) STRICT;
CREATE TABLE IF NOT EXISTS offer (
    reading_id INTEGER NOT NULL REFERENCES reading (id), sku TEXT NOT NULL, name TEXT NOT NULL,
    variant TEXT, gtin TEXT, seller TEXT, in_stock INTEGER NOT NULL,
    cents INTEGER, card_cents INTEGER,
    PRIMARY KEY (reading_id, sku),
    CHECK (card_cents >= cents),
    CHECK ((in_stock = 1 AND cents > 0) OR (in_stock = 0 AND cents IS NULL))
) STRICT;
CREATE TABLE IF NOT EXISTS visit (
    id INTEGER PRIMARY KEY, site TEXT NOT NULL, url TEXT NOT NULL, seen_at TEXT NOT NULL,
    verdict TEXT NOT NULL, http_status INTEGER, protection TEXT, present TEXT NOT NULL, evidence TEXT, kind TEXT
) STRICT;
CREATE INDEX IF NOT EXISTS idx_offer_gtin ON offer (gtin);
"""

# The last good reading of each address, so a block today does not erase what was known.
LATEST = """
SELECT r.store, r.url, r.read_at, o.* FROM offer o JOIN reading r ON r.id = o.reading_id
WHERE r.id IN (SELECT MAX(id) FROM reading WHERE verdict = 'ok' GROUP BY store, url)
"""

# Days are counted in Brasília, where every store is. Two runs on one day count as one: the last.
DAYS = """
SELECT DATE(r.read_at, '-3 hours') AS day, r.store,
    SUM(r.verdict = 'ok') AS ok, SUM(r.verdict = 'not_found') AS gone,
    (SELECT COUNT(*) FROM product p
     WHERE p.store = r.store AND DATE(p.added_at, '-3 hours') <= DATE(r.read_at, '-3 hours')) AS followed
FROM reading r
WHERE r.id IN (SELECT MAX(id) FROM reading GROUP BY store, url, DATE(read_at, '-3 hours'))
GROUP BY 1, 2 ORDER BY 1, 2
"""

# Compares each offer with the previous good reading of the same one, so a failed day is not a change.
CHANGES = """
SELECT * FROM (
    SELECT r.store, r.url, DATE(r.read_at, '-3 hours') AS day, o.name, o.variant, o.in_stock, o.cents,
        LAG(o.in_stock) OVER offer_history AS was_in_stock, LAG(o.cents) OVER offer_history AS was_cents
    FROM offer o JOIN reading r ON r.id = o.reading_id
    WINDOW offer_history AS (PARTITION BY r.store, r.url, o.sku ORDER BY r.id)
) WHERE was_in_stock IS NOT NULL AND (in_stock <> was_in_stock OR cents <> was_cents)
ORDER BY day DESC, store, name
"""

VISITS = """
SELECT DATE(seen_at, '-3 hours') AS day, STRFTIME('%H:%M', seen_at, '-3 hours') AS time,
    site, url, verdict, http_status, protection, present, kind FROM visit
ORDER BY id
"""


class History:
    def __init__(self, path: Path | str) -> None:
        self.path = path
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        if "kind" not in {r["name"] for r in self.db.execute("PRAGMA table_info(visit)")}:
            self.db.execute("ALTER TABLE visit ADD COLUMN kind TEXT")

    def close(self) -> None:
        self.db.close()

    def track(self, store: str, urls: Iterable[str], now: datetime) -> int:
        with self.db:
            rows = [(store, url, now.isoformat()) for url in urls]
            before = self.db.total_changes
            self.db.executemany("INSERT OR IGNORE INTO product VALUES (?, ?, ?)", rows)
            return self.db.total_changes - before

    def tracked(self, store: str) -> list[str]:
        rows = self.db.execute("SELECT url FROM product WHERE store = ? ORDER BY url", (store,))
        return [row["url"] for row in rows]

    def save(
        self,
        store: str,
        url: str,
        now: datetime,
        verdict: Verdict,
        offers: list[Offer],
        status: int | None = None,
        protection: str | None = None,
        present: Iterable[str] = (),
        reason: str | None = None,
    ) -> None:
        if (verdict is Verdict.OK) != bool(offers):
            raise ValueError(f"{verdict} with {len(offers)} offers")
        with self.db:
            reading = self.db.execute(
                "INSERT INTO reading (store, url, read_at, verdict, http_status, protection, present, reason)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (store, url, now.isoformat(), verdict, status, protection, ", ".join(present), reason),
            ).lastrowid
            self.db.executemany(
                "INSERT INTO offer VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        reading,
                        o.sku,
                        o.name,
                        o.variant,
                        o.gtin,
                        o.seller,
                        o.in_stock,
                        _cents(o.price),
                        _cents(o.card_price),
                    )
                    for o in offers
                ],
            )

    def save_visit(self, visit: Visit, now: datetime) -> None:
        seen = visit.page.diagnosis
        with self.db:
            self.db.execute(
                "INSERT INTO visit (site, url, seen_at, verdict, http_status, protection, present, evidence, kind)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    visit.site,
                    visit.url,
                    now.isoformat(),
                    seen.verdict,
                    visit.page.status,
                    seen.acted,
                    ", ".join(seen.present),
                    seen.evidence,
                    seen.kind,
                ),
            )

    def visits(self) -> list[sqlite3.Row]:
        """Every visit to the sites of the radar, oldest first. Two visits on one day may get different answers."""
        return self.db.execute(VISITS).fetchall()

    def summary(self) -> list[sqlite3.Row]:
        """The latest reading of each followed address, counted by store, verdict and protection."""
        return self.db.execute(
            "SELECT store, verdict, protection, COUNT(*) AS pages FROM reading"
            " WHERE id IN (SELECT MAX(id) FROM reading GROUP BY store, url)"
            " AND (store, url) IN (SELECT store, url FROM product)"
            " GROUP BY store, verdict, protection ORDER BY store, pages DESC"
        ).fetchall()

    def present(self) -> dict[str, set[str]]:
        """The protections seen on the latest page of each followed address, by store."""
        found: dict[str, set[str]] = {}
        for row in self.db.execute(
            "SELECT DISTINCT store, present FROM reading WHERE id IN (SELECT MAX(id) FROM reading GROUP BY store, url)"
        ):
            found.setdefault(row["store"], set()).update(p for p in row["present"].split(", ") if p)
        return found

    @staticmethod
    def day_of(read_at: str) -> str:
        return (datetime.fromisoformat(read_at) - timedelta(hours=3)).date().isoformat()

    def days(self) -> list[sqlite3.Row]:
        return self.db.execute(DAYS).fetchall()

    def changes(self) -> list[sqlite3.Row]:
        return self.db.execute(CHANGES).fetchall()

    def same_product(self) -> list[tuple[str, list[sqlite3.Row]]]:
        """Products on sale in two or more stores, matched by barcode and never by name."""
        groups: dict[str, list[sqlite3.Row]] = {}
        for row in self.db.execute(LATEST + " AND o.gtin IS NOT NULL AND o.in_stock = 1 ORDER BY o.cents, r.store"):
            groups.setdefault(row["gtin"], []).append(row)
        return [(code, rows) for code, rows in sorted(groups.items()) if len({r["store"] for r in rows}) > 1]


def plain(name: str | None) -> str:
    """The name without capitals, accents and extra spaces."""
    letters = unicodedata.normalize("NFKD", name or "")
    return " ".join("".join(c for c in letters if not unicodedata.combining(c)).casefold().split())


def one_seller(rows: Iterable[sqlite3.Row]) -> bool:
    """Whether all the offers have the same seller. Stores write one name with other capitals and accents."""
    names = {plain(row["seller"]) for row in rows}
    return len(names) == 1 and names != {""}


def _cents(price: Decimal | None) -> int | None:
    return None if price is None else int(price * 100)
