"""SQLite history. A failed reading is stored as a failure, never as a price or as sold out.

Every reading is kept, but its offers are written only when they differ from the last good reading of the same page: on
most days no price changes. The views `readings` and `offers` give each reading back in full.
"""

import sqlite3
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from price_witness.models import Offer, Verdict
from price_witness.radar import Visit

SCHEMA = """
CREATE TABLE IF NOT EXISTS product (
    store TEXT NOT NULL, url TEXT NOT NULL, added_at TEXT NOT NULL,
    PRIMARY KEY (store, url)
) STRICT;
CREATE TABLE IF NOT EXISTS page (
    id INTEGER PRIMARY KEY, store TEXT NOT NULL, url TEXT NOT NULL,
    UNIQUE (store, url)
) STRICT;
CREATE TABLE IF NOT EXISTS run (id INTEGER PRIMARY KEY, began_at TEXT NOT NULL UNIQUE) STRICT;
CREATE TABLE IF NOT EXISTS reading (
    id INTEGER PRIMARY KEY, page_id INTEGER NOT NULL REFERENCES page (id), run_id INTEGER NOT NULL REFERENCES run (id),
    verdict TEXT NOT NULL, http_status INTEGER, protection TEXT, present TEXT NOT NULL, reason TEXT,
    offers_id INTEGER REFERENCES reading (id), -- the reading that wrote these offers: itself, or an earlier equal one
    CHECK ((verdict = 'ok') = (offers_id IS NOT NULL))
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
CREATE INDEX IF NOT EXISTS idx_reading_page ON reading (page_id);
CREATE VIEW IF NOT EXISTS readings AS
    SELECT r.id, p.store, p.url, run.began_at AS read_at, r.verdict, r.http_status, r.protection, r.present, r.reason
    FROM reading r JOIN page p ON p.id = r.page_id JOIN run ON run.id = r.run_id;
CREATE VIEW IF NOT EXISTS offers AS
    SELECT r.id AS reading_id, o.sku, o.name, o.variant, o.gtin, o.seller, o.in_stock, o.cents, o.card_cents
    FROM reading r JOIN offer o ON o.reading_id = r.offers_id;
"""

OFFER = "sku, name, variant, gtin, seller, in_stock, cents, card_cents"

# The last good reading of each address, so a block today does not erase what was known.
LATEST = """
SELECT r.store, r.url, r.read_at, o.* FROM offers o JOIN readings r ON r.id = o.reading_id
WHERE r.id IN (SELECT MAX(id) FROM readings WHERE verdict = 'ok' GROUP BY store, url)
"""

# Days are counted in Brasília, where every store is. Two runs on one day count as one: the last.
DAYS = """
SELECT DATE(r.read_at, '-3 hours') AS day, r.store,
    SUM(r.verdict = 'ok') AS ok, SUM(r.verdict = 'not_found') AS gone,
    (SELECT COUNT(*) FROM product p
     WHERE p.store = r.store AND DATE(p.added_at, '-3 hours') <= DATE(r.read_at, '-3 hours')) AS followed
FROM readings r
WHERE r.id IN (SELECT MAX(id) FROM readings GROUP BY store, url, DATE(read_at, '-3 hours'))
GROUP BY 1, 2 ORDER BY 1, 2
"""

# The last run of a store alone. A day with a good run and then a refused one still has a good reading of most products.
LAST_RUN = """
SELECT DATE(r.read_at, '-3 hours') AS day, r.store,
    SUM(r.verdict = 'ok') AS ok, SUM(r.verdict = 'not_found') AS gone,
    (SELECT COUNT(*) FROM product p
     WHERE p.store = r.store AND DATE(p.added_at, '-3 hours') <= DATE(r.read_at, '-3 hours')) AS followed
FROM readings r
WHERE r.id IN (
    SELECT MAX(id) FROM readings
    WHERE store = ? AND read_at = (SELECT MAX(read_at) FROM readings WHERE store = ?) GROUP BY url
)
GROUP BY 1, 2
"""

# What was not read on the last day of each store, by the last reading of each address on that day.
FAILURES = """
SELECT r.store, r.verdict, r.protection, COUNT(*) AS pages FROM readings r
JOIN (SELECT store, MAX(DATE(read_at, '-3 hours')) AS day FROM readings GROUP BY store) last
    ON last.store = r.store AND last.day = DATE(r.read_at, '-3 hours')
WHERE r.id IN (SELECT MAX(id) FROM readings GROUP BY store, url, DATE(read_at, '-3 hours')) AND r.verdict <> 'ok'
GROUP BY r.store, r.verdict, r.protection ORDER BY r.store, pages DESC, r.verdict
"""

# Compares each offer with the previous good reading of the same one, so a failed day is not a change.
# Dafiti only names the sizes on sale: one that has just sold out keeps the name it had.
CHANGES = """
SELECT * FROM (
    SELECT r.store, r.url, DATE(r.read_at, '-3 hours') AS day, o.name, o.in_stock, o.cents,
        COALESCE(o.variant, LAG(o.variant) OVER offer_history) AS variant,
        LAG(o.in_stock) OVER offer_history AS was_in_stock, LAG(o.cents) OVER offer_history AS was_cents
    FROM offers o JOIN readings r ON r.id = o.reading_id
    WINDOW offer_history AS (PARTITION BY r.store, r.url, o.sku ORDER BY r.id)
) WHERE was_in_stock IS NOT NULL AND (in_stock <> was_in_stock OR cents <> was_cents)
ORDER BY day DESC, store, name
"""

# The last good reading of each address on each day.
DAILY = """
SELECT r.store, r.url, o.sku, o.name, DATE(r.read_at, '-3 hours') AS day, o.in_stock, o.cents
FROM offers o JOIN readings r ON r.id = o.reading_id
WHERE r.id IN (
    SELECT MAX(id) FROM readings WHERE verdict = 'ok' AND DATE(read_at, '-3 hours') >= ?
    GROUP BY store, url, DATE(read_at, '-3 hours')
) ORDER BY day, r.store, r.url, o.sku
"""

VISITS = """
SELECT DATE(seen_at, '-3 hours') AS day, STRFTIME('%H:%M', seen_at, '-3 hours') AS time,
    site, url, verdict, http_status, protection, present, kind FROM visit
ORDER BY id
"""


def expected(days: Sequence[sqlite3.Row]) -> int:
    """How many products the last of these days of one store should have read.

    Only products gone since an earlier day are left out. One that is gone for the first time counts as not read:
    when a store changes its addresses, every page answers 404 at once, and that is not products taken off sale.
    """
    *before, last = days
    known = max((row["gone"] for row in before), default=0)
    return int(last["followed"] - min(last["gone"], known))


class History:
    def __init__(self, path: Path | str) -> None:
        self.path = path
        self.db = sqlite3.connect(path, timeout=30)
        self.db.row_factory = sqlite3.Row
        if "url" in {r["name"] for r in self.db.execute("PRAGMA table_info(reading)")}:
            self._convert()
        self.db.executescript(SCHEMA)
        if "kind" not in {r["name"] for r in self.db.execute("PRAGMA table_info(visit)")}:
            self.db.execute("ALTER TABLE visit ADD COLUMN kind TEXT")

    def _convert(self) -> None:
        """Rewrites a history from before 2026-12-25, when every reading repeated its address, time and offers."""
        self.db.executescript(
            "BEGIN IMMEDIATE; DROP INDEX IF EXISTS idx_offer_gtin;"
            " ALTER TABLE offer RENAME TO old_offer; ALTER TABLE reading RENAME TO old_reading;" + SCHEMA
        )
        for row in self.db.execute("SELECT * FROM old_reading ORDER BY id").fetchall():
            offers = self.db.execute(f"SELECT {OFFER} FROM old_offer WHERE reading_id = ? ORDER BY rowid", (row["id"],))
            self._write(tuple(row), [tuple(o) for o in offers])
        # Not `executescript`, which would commit before the first of the two.
        self.db.execute("DROP TABLE old_offer")
        self.db.execute("DROP TABLE old_reading")
        self.db.commit()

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
        found = [
            (o.sku, o.name, o.variant, o.gtin, o.seller, int(o.in_stock), _cents(o.price), _cents(o.card_price))
            for o in offers
        ]
        with self.db:
            self._write(
                (None, store, url, now.isoformat(), verdict, status, protection, ", ".join(present), reason), found
            )

    def _write(self, reading: tuple[Any, ...], offers: list[tuple[Any, ...]]) -> None:
        key, store, url, read_at, *result = reading
        self.db.execute("INSERT OR IGNORE INTO page (store, url) VALUES (?, ?)", (store, url))
        self.db.execute("INSERT OR IGNORE INTO run (began_at) VALUES (?)", (read_at,))
        page = self.db.execute("SELECT id FROM page WHERE store = ? AND url = ?", (store, url)).fetchone()["id"]
        run = self.db.execute("SELECT id FROM run WHERE began_at = ?", (read_at,)).fetchone()["id"]
        if key is None:
            key = self.db.execute("SELECT COALESCE(MAX(id), 0) + 1 AS id FROM reading").fetchone()["id"]

        source = None
        if offers:
            source = self.db.execute(
                "SELECT offers_id FROM reading WHERE page_id = ? AND verdict = 'ok' ORDER BY id DESC LIMIT 1", (page,)
            ).fetchone()
            source = source and source["offers_id"]
            last = self.db.execute(f"SELECT {OFFER} FROM offer WHERE reading_id = ?", (source,))
            if Counter(tuple(o) for o in last) != Counter(offers):
                source = key
                self.db.executemany(
                    f"INSERT INTO offer (reading_id, {OFFER}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [(key, *o) for o in offers],
                )
        self.db.execute("INSERT INTO reading VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (key, page, run, *result, source))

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
            "SELECT store, verdict, protection, COUNT(*) AS pages FROM readings"
            " WHERE id IN (SELECT MAX(id) FROM readings GROUP BY store, url)"
            " AND (store, url) IN (SELECT store, url FROM product)"
            " GROUP BY store, verdict, protection ORDER BY store, pages DESC"
        ).fetchall()

    def present(self) -> dict[str, set[str]]:
        """The protections seen on the latest page of each followed address, by store."""
        found: dict[str, set[str]] = {}
        for row in self.db.execute(
            "SELECT DISTINCT store, present FROM readings"
            " WHERE id IN (SELECT MAX(id) FROM readings GROUP BY store, url)"
        ):
            found.setdefault(row["store"], set()).update(p for p in row["present"].split(", ") if p)
        return found

    @staticmethod
    def day_of(read_at: str) -> str:
        return (datetime.fromisoformat(read_at) - timedelta(hours=3)).date().isoformat()

    def days(self) -> list[sqlite3.Row]:
        return self.db.execute(DAYS).fetchall()

    def last_run(self, store: str) -> sqlite3.Row:
        """The same columns as `days`, for the last run of a store that has readings."""
        row: sqlite3.Row = self.db.execute(LAST_RUN, (store, store)).fetchone()
        return row

    def failures(self) -> list[sqlite3.Row]:
        return self.db.execute(FAILURES).fetchall()

    def changes(self) -> list[sqlite3.Row]:
        return self.db.execute(CHANGES).fetchall()

    def daily(self, since: str) -> list[sqlite3.Row]:
        """Each offer once a day, from the day `since` on. A day without a good reading has no row."""
        return self.db.execute(DAILY, (since,)).fetchall()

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
