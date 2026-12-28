import random
import sqlite3
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from html import escape
from pathlib import Path

import httpx
import pytest

from price_witness import cli, page
from price_witness.cli import main
from price_witness.collect import collect, product_urls, read_page
from price_witness.diagnose import PROTECTIONS, diagnose
from price_witness.fetch import Client, Page, RobotsDenied
from price_witness.history import History
from price_witness.models import LayoutChanged, Offer, Verdict
from price_witness.pairs import suggest
from price_witness.radar import SITES, Visit, visit
from price_witness.stores import STORES
from tests.conftest import BLOCKS, PAGES

NOW = datetime(2026, 12, 23, tzinfo=UTC)
PANVEL = STORES["panvel"]
URL = "https://www.panvel.com/panvel/gamaline-v-15-capsulas/p-328081"
ROBOTS = "User-agent: *\nDisallow: /private\n"


def client(pages: dict[str, httpx.Response | str], robots: str = ROBOTS, status: int = 200) -> Client:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(status, text=robots)
        page = pages.get(str(request.url), httpx.Response(404))
        return httpx.Response(200, text=page) if isinstance(page, str) else page

    return Client("www.panvel.com", transport=httpx.MockTransport(answer), sleep=lambda _: None)


def test_robots_txt_is_respected() -> None:
    with pytest.raises(RobotsDenied):
        client({}).page("https://www.panvel.com/private/1")
    with pytest.raises(RobotsDenied):
        client({}, status=404).page(URL)


def test_there_is_a_pause_between_requests() -> None:
    pauses: list[float] = []
    http = client({URL: PAGES["panvel-discount"]})
    http._sleep = pauses.append
    http.page(URL)
    http.page(URL)
    assert len(pauses) == 2 and all(2.5 < p <= 3 for p in pauses)


def test_reads_a_product() -> None:
    result = read_page(client({URL: PAGES["panvel-discount"]}), PANVEL, URL)
    assert result.verdict is Verdict.OK and str(result.offers[0].price) == "113.59"


def test_a_changed_layout_is_reported_with_the_reason() -> None:
    page = PAGES["panvel-discount"].replace("deal-price", "new-price")
    result = read_page(client({URL: page}), PANVEL, URL)
    assert result.verdict is Verdict.LAYOUT_CHANGED and result.offers == [] and "display" in str(result.reason)


def test_stops_when_the_store_refuses() -> None:
    saved = BLOCKS["datadome"]
    asked = []

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=ROBOTS)
        asked.append(request.url.path)
        return httpx.Response(saved["status"], headers=saved["headers"], text=saved["excerpts"])

    http = Client("www.panvel.com", transport=httpx.MockTransport(answer), sleep=lambda _: None)
    results = list(collect(http, PANVEL, [f"https://www.panvel.com/a/p-{i}" for i in range(9)]))
    assert len(asked) == len(results) == 2 and {r.verdict for r in results} == {Verdict.CHALLENGE}


def test_sitemap_without_products_is_an_error() -> None:
    index = "<sitemapindex><sitemap><loc>https://www.panvel.com/sitemaps/product_1.xml</loc></sitemap></sitemapindex>"
    child = f"<urlset><url><loc>{URL}</loc></url><url><loc>https://www.panvel.com/about</loc></url></urlset>"
    pages: dict[str, httpx.Response | str] = {PANVEL.sitemap: index}
    pages["https://www.panvel.com/sitemaps/product_1.xml"] = child
    assert product_urls(client(pages), PANVEL, 1, random.Random(1)) == [URL]
    for broken in ("<urlset></urlset>", index.replace("product", "page")):
        with pytest.raises(LayoutChanged):
            product_urls(client({**pages, PANVEL.sitemap: broken}), PANVEL, 1, random.Random(1))


def test_a_sitemap_that_is_not_an_index_lists_the_products_itself() -> None:
    natura = STORES["natura"]
    product, shelf = "https://www.natura.com.br/p/gloss/NATBRA-215523", "https://www.natura.com.br/c/cabelos"
    listed = f"<urlset><url><loc>{shelf}</loc></url><url><loc>{product}</loc></url></urlset>"
    assert product_urls(client({natura.sitemap: listed}), natura, 1, random.Random(1)) == [product]


def test_a_block_does_not_change_what_was_known() -> None:
    history = History(":memory:")
    for store, name, url in (("panvel", "panvel-discount", URL), ("epoca", "epoca-marketplace", "e")):
        history.save(store, url, NOW, Verdict.OK, STORES[store].read(PAGES[name]), 200)
    assert history.same_product() == []
    history.db.execute("UPDATE offer SET gtin = '07896083400607'")
    before = [[tuple(r) for r in rows] for _, rows in history.same_product()]
    history.track("panvel", [URL], NOW)
    history.save("panvel", URL, NOW, Verdict.CHALLENGE, [], 403, "datadome")
    assert before and [[tuple(r) for r in rows] for _, rows in history.same_product()] == before
    assert ("panvel", "challenge", "datadome", 1) in [tuple(r) for r in history.summary()]


def test_a_failure_cannot_be_stored_as_an_offer() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    for verdict, found in ((Verdict.OK, []), (Verdict.BLOCKED, offers)):
        with pytest.raises(ValueError):
            history.save("panvel", URL, NOW, verdict, found)


def rows(history: History, query: str) -> list[tuple[object, ...]]:
    return [tuple(row) for row in history.db.execute(query)]


def test_offers_are_written_only_when_they_change() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    cheaper = changed(offers, price=Decimal("99.90"))
    days: list[list[Offer]] = [offers, offers, [], offers, cheaper, offers]
    for i, found in enumerate(days):
        verdict = Verdict.OK if found else Verdict.BLOCKED
        history.save("panvel", URL, NOW + timedelta(days=i), verdict, found)
    # The refusal on the third day does not make the fourth one be written again.
    assert rows(history, "SELECT DISTINCT reading_id FROM offer") == [(1,), (5,), (6,)]
    assert rows(history, "SELECT reading_id, cents FROM offers ORDER BY 1") == [
        (1, 11359), (2, 11359), (4, 11359), (5, 9990), (6, 11359)
    ]  # fmt: skip
    # The same offers on another page are of another product.
    history.save("panvel", f"{URL}1", NOW, Verdict.OK, offers)
    assert rows(history, "SELECT MAX(reading_id) FROM offer") == [(7,)]


@pytest.mark.parametrize("field", ["name", "variant", "gtin", "seller", "price", "card_price", "in_stock"])
def test_a_change_in_any_field_is_written(field: str) -> None:
    history = History(":memory:")
    offer = Offer("panvel", "1", "Soap", True, Decimal(10), "Panvel", "7896083400607", "90g", Decimal(12))
    other = {"name": "Gel", "price": Decimal(9), "card_price": Decimal(13), "in_stock": False}.get(field, "other")
    gone = {"price": None, "card_price": None} if field == "in_stock" else {}
    for i, found in enumerate(([offer], changed([offer], **{field: other, **gone}))):
        history.save("panvel", URL, NOW + timedelta(days=i), Verdict.OK, found)
    assert rows(history, "SELECT COUNT(*) FROM offer") == [(2,)]


def test_a_history_in_the_old_format_is_converted_without_loss(tmp_path: Path) -> None:
    path = tmp_path / "prices.db"
    old = sqlite3.connect(path)
    old.executescript("""
        CREATE TABLE product (store TEXT NOT NULL, url TEXT NOT NULL, added_at TEXT NOT NULL, PRIMARY KEY (store, url));
        CREATE TABLE reading (id INTEGER PRIMARY KEY, store TEXT NOT NULL, url TEXT NOT NULL, read_at TEXT NOT NULL,
            verdict TEXT NOT NULL, http_status INTEGER, protection TEXT, present TEXT NOT NULL, reason TEXT) STRICT;
        CREATE TABLE offer (reading_id INTEGER NOT NULL REFERENCES reading (id), sku TEXT NOT NULL, name TEXT NOT NULL,
            variant TEXT, gtin TEXT, seller TEXT, in_stock INTEGER NOT NULL, cents INTEGER, card_cents INTEGER,
            PRIMARY KEY (reading_id, sku)) STRICT;
        CREATE INDEX idx_offer_gtin ON offer (gtin);
        INSERT INTO product VALUES ('panvel', 'a', '2026-12-23');
        INSERT INTO reading VALUES (1, 'panvel', 'a', '2026-12-23T10:00:00+00:00', 'ok', 200, NULL, 'akamai', NULL),
            (2, 'epoca', 'a', '2026-12-23T10:00:00+00:00', 'blocked', 403, 'akamai', '', 'status 403'),
            (4, 'panvel', 'a', '2026-12-24T10:00:00+00:00', 'ok', 200, NULL, '', NULL),
            (5, 'panvel', 'a', '2026-12-25T10:00:00+00:00', 'ok', 200, NULL, '', NULL);
        INSERT INTO offer VALUES (1, 'x', 'Soap', NULL, '789', 'P', 1, 990, 1100),
            (1, 'y', 'Gel', 'G', NULL, NULL, 0, NULL, NULL), (4, 'y', 'Gel', 'G', NULL, NULL, 0, NULL, NULL),
            (4, 'x', 'Soap', NULL, '789', 'P', 1, 990, 1100),
            (5, 'x', 'Soap', NULL, '789', 'P', 1, 890, 1100);
    """)  # fmt: skip
    readings = old.execute("SELECT * FROM reading ORDER BY id").fetchall()
    offers = old.execute("SELECT * FROM offer ORDER BY reading_id, sku").fetchall()
    old.close()
    for _ in range(2):  # The second time there is nothing to convert.
        history = History(path)
        assert rows(history, "SELECT * FROM readings ORDER BY id") == readings
        assert rows(history, "SELECT * FROM offers ORDER BY reading_id, sku") == offers
        assert rows(history, "SELECT DISTINCT reading_id FROM offer") == [(1,), (5,)]
        assert rows(history, "SELECT name FROM sqlite_master WHERE name LIKE 'old%'") == []
        history.close()
    history = History(path)
    history.save("panvel", "a", NOW, Verdict.CHALLENGE, [], 403)
    assert rows(history, "SELECT MAX(id) FROM readings") == [(6,)] and history.tracked("panvel") == ["a"]


def test_pairs_come_from_the_words_and_are_used_once() -> None:
    first = ["https://a/panvel/creme-dental-elmex-sensitive-110g/p-1", "https://a/panvel/shampoo-seda-325ml/p-2"]
    second = ["https://b/creme-dental-elmex-sensitive-110g/p", "https://b/elmex-sensitive-creme-dental-110g/p"]
    assert [a for a, _ in suggest(first, second, 10)] == first[:1]


def test_command_line_from_the_sitemap_to_the_report(tmp_path, capsys, monkeypatch) -> None:
    """Two stores sell the same barcode; a third one answers every request with a challenge."""
    pages = {}
    code = "8411061081006"
    for name, saved, path in (("panvel", "panvel-discount", "a/p-1"), ("epoca", "epoca-size-sold-out", "a/p")):
        store = STORES[name]
        pages[store.sitemap] = f"<loc>https://{store.host}/product_1.xml</loc>"
        pages[f"https://{store.host}/product_1.xml"] = f"<loc>https://{store.host}/{path}</loc>"
        pages[f"https://{store.host}/{path}"] = PAGES[saved].replace("7896083400607", code)

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=ROBOTS)
        if request.url.host == STORES["carrefour"].host:
            return httpx.Response(403, headers={"cf-mitigated": "challenge"}, text="<title>Just a moment...</title>")
        return httpx.Response(200, text=pages[str(request.url)])

    transport = httpx.MockTransport(answer)
    monkeypatch.setattr(cli, "Client", lambda host: Client(host, transport=transport, sleep=lambda _: None))
    database = ["--db", str(tmp_path / "prices.db")]
    main([*database, "track", "panvel", "epoca", "carrefour"])
    assert "carrefour: sitemap not read (HTTPStatusError" in capsys.readouterr().out
    History(tmp_path / "prices.db").track("carrefour", ["https://www.carrefour.com.br/x/p"], NOW)
    main([*database, "collect"])
    assert "carrefour: {'challenge': 1}" in capsys.readouterr().out
    main([*database, "report"])
    out = capsys.readouterr().out
    assert "1 products on sale in more than one store, by barcode; 0 from the same seller" in out and "0" + code in out
    assert out.index("113.59") < out.index("236.54") < out.index("R$ 248.99 by card")


def test_command_line_report(tmp_path, capsys) -> None:
    path = str(tmp_path / "prices.db")
    main(["--db", path, "collect"])
    main(["--db", path, "report"])
    out = capsys.readouterr().out
    assert "nothing tracked yet" in out and "0 products on sale in more than one store" in out


def changed(offers: list[Offer], **fields: object) -> list[Offer]:
    return [replace(o, **fields) for o in offers]


def test_changes_skip_the_days_that_failed() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    history.track("panvel", [URL], NOW)
    history.save("panvel", URL, NOW, Verdict.OK, offers)
    history.save("panvel", URL, NOW + timedelta(days=1), Verdict.BLOCKED, [], 403)
    history.save("panvel", URL, NOW + timedelta(days=2), Verdict.OK, offers)
    assert history.changes() == []
    history.save("panvel", URL, NOW + timedelta(days=3), Verdict.OK, changed(offers, price=Decimal("99.90")))
    sold_out = changed(offers, in_stock=False, price=None, seller=None)
    history.save("panvel", URL, NOW + timedelta(days=4), Verdict.OK, sold_out)
    history.save("panvel", URL, NOW + timedelta(days=5), Verdict.OK, offers)
    seen = [(r["was_cents"], r["cents"], r["was_in_stock"], r["in_stock"]) for r in history.changes()]
    assert seen == [(None, 11359, 0, 1), (9990, None, 1, 0), (11359, 9990, 1, 1)]


def test_a_day_ends_at_midnight_in_brasilia() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    late = datetime(2026, 12, 24, 2, 59, tzinfo=UTC)
    history.track("panvel", [URL], late)
    for when in (late - timedelta(hours=5), late, late + timedelta(minutes=1)):
        history.save("panvel", URL, when, Verdict.OK, offers)
    assert [(r["day"], r["ok"]) for r in history.days()] == [("2026-12-23", 1), ("2026-12-24", 1)]
    assert History.day_of(late.isoformat()) == "2026-12-23"


def test_a_store_that_reads_too_little_is_unhealthy() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    history.track("panvel", [f"{URL}{i}" for i in range(5)], NOW)
    history.save("panvel", f"{URL}0", NOW, Verdict.OK, offers)
    history.save("panvel", f"{URL}1", NOW, Verdict.CHALLENGE, [], 403, "datadome")
    # Three were never tried, after the refusals: they count as not read.
    assert cli.unhealthy(history, ["panvel"], 80) == ["panvel: 1 of 5 products read"]
    for i in range(1, 5):
        history.save("panvel", f"{URL}{i}", NOW, Verdict.OK if i < 4 else Verdict.NOT_FOUND, offers if i < 4 else [])
    assert cli.unhealthy(history, ["panvel"], 80) == []


def test_a_second_run_that_is_refused_on_the_same_day_is_unhealthy() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    urls = [f"{URL}{i}" for i in range(10)]
    history.track("panvel", urls, NOW)
    for url in urls:
        history.save("panvel", url, NOW, Verdict.OK, offers)
    assert cli.unhealthy(history, ["panvel"], 80) == []
    for url in urls[:2]:
        history.save("panvel", url, NOW + timedelta(hours=1), Verdict.CHALLENGE, [], 403, "datadome")
    assert [(r["day"], r["ok"]) for r in history.days()] == [("2026-12-22", 8)]  # what the day has is still published
    assert cli.unhealthy(history, ["panvel"], 80) == ["panvel: 0 of 10 products read"]


def test_the_page_says_what_was_not_read_on_the_last_day_only() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    urls = [f"{URL}{i}" for i in range(5)]
    history.track("panvel", urls, NOW)
    for i, url in enumerate(urls):
        history.save("panvel", url, NOW, *((Verdict.OK, offers) if i < 4 else (Verdict.LAYOUT_CHANGED, [])))
    assert "<td>1 layout changed</td>" in page._health(history.days(), history)
    later = NOW + timedelta(days=1)
    history.save("panvel", urls[0], later, Verdict.OK, offers)
    history.save("panvel", urls[1], later, Verdict.IN_STORE_ONLY, [], 200)
    history.save("panvel", urls[2], later, Verdict.CHALLENGE, [], 403, "datadome")
    html = page._health(history.days(), history)
    assert "1 of 5</td><td>1 challenge (datadome), 1 in store only, 2 not tried</td>" in html


def test_sizes_named_in_the_product_name_are_separate_changes() -> None:
    history = History(":memory:")
    first = changed(STORES["epoca"].read(PAGES["epoca-three-sizes"]), price=Decimal(50), card_price=None)
    assert len({o.name for o in first}) == 3
    history.save("epoca", "e/p", NOW, Verdict.OK, first)
    history.save("epoca", "e/p", NOW + timedelta(days=1), Verdict.OK, changed(first, price=Decimal(40)))
    html = page._changes(history, "2026-12-23")
    assert "<p>3 changes since" in html and all(escape(o.name) in html for o in first)


def test_a_store_whose_pages_vanish_together_is_unhealthy() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    urls = [f"{URL}{i}" for i in range(10)]
    history.track("panvel", urls, NOW)

    def day(number: int, gone: int) -> list[str]:
        for i, url in enumerate(urls):
            verdict, found = (Verdict.NOT_FOUND, []) if i < gone else (Verdict.OK, offers)
            history.save("panvel", url, NOW + timedelta(days=number), verdict, found)
        return cli.unhealthy(history, ["panvel"], 80)

    assert day(0, gone=10) == ["panvel: 0 of 10 products read, 10 gone"]  # on the first day too
    assert day(1, gone=2) == []
    assert day(2, gone=2) == []
    # A few products leaving, one day after another, is the life of a store.
    history = History(":memory:")
    history.track("panvel", urls, NOW)
    assert [day(n, gone=n) for n in range(1, 7)] == [[]] * 6
    # Most of them on the same day is not.
    history = History(":memory:")
    history.track("panvel", urls, NOW)
    assert day(0, gone=1) == []
    assert day(1, gone=9) == ["panvel: 1 of 10 products read, 9 gone"]
    assert 'class="bad"' in page.render(history)
    # And a store with nothing left to read is never healthy.
    assert day(2, gone=10) == day(3, gone=10) == ["panvel: 0 of 10 products read, 10 gone"]


def test_keeps_some_of_the_pages_that_could_not_be_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    broken = PAGES["panvel-discount"].replace("deal-price", "new-price") + "\r\né"
    urls = [f"{URL}{i}" for i in range(7)]
    answers: dict[str, httpx.Response | str] = dict.fromkeys(urls[2:], broken)
    answers[urls[1]] = PAGES["panvel-discount"]
    answers[urls[0]] = httpx.Response(404, text="gone")
    monkeypatch.setattr(cli, "Client", lambda host: client(answers))
    database, folder = tmp_path / "prices.db", tmp_path / "failed"
    History(database).track("panvel", urls, NOW)

    main(["--db", str(database), "collect", "panvel"])
    assert not folder.exists()
    main(["--db", str(database), "collect", "panvel", "--keep-failed", str(folder)])
    names = [f"panvel-{i}.html" for i in (1, 2, 3)]
    assert sorted(p.name for p in folder.iterdir()) == [*names, "panvel.tsv"]
    assert (folder / names[0]).read_bytes() == broken.encode()
    rows = [line.split("\t") for line in (folder / "panvel.tsv").read_text("utf-8").splitlines()]
    assert [r[0] for r in rows] == names and {r[1] for r in rows} == {"layout_changed"}
    assert len({r[4] for r in rows}) == 3 and {r[4] for r in rows} <= set(urls[2:]) and "display" in rows[0][3]


def test_a_refusal_is_kept_and_a_page_that_was_read_is_not(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    saved = BLOCKS["datadome"]
    refusal = httpx.Response(saved["status"], headers=saved["headers"], text=saved["excerpts"])
    monkeypatch.setattr(cli, "Client", lambda host: client({URL: PAGES["panvel-discount"], f"{URL}1": refusal}))
    history = History(tmp_path / "prices.db")
    history.track("panvel", [URL], NOW)
    cli.run(history, ["panvel"], tmp_path / "failed")
    assert not (tmp_path / "failed").exists()
    history.track("panvel", [f"{URL}1"], NOW)
    cli.run(history, ["panvel"], tmp_path / "failed")
    assert (tmp_path / "failed" / "panvel-1.html").read_text("utf-8") == saved["excerpts"]


def test_a_collection_that_goes_past_midnight_counts_as_one_day(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # On 2026-12-23 a run that began at 23:56 reported four stores as not read: only the pages after midnight counted.
    clock = [datetime(2026, 12, 24, 2, 59, 59, tzinfo=UTC)]

    class Clock(datetime):
        @classmethod
        def now(cls, tz: object = None) -> datetime:  # type: ignore[override]
            clock[0] += timedelta(seconds=30)
            return clock[0]

    urls = [f"{URL}{i}" for i in range(5)]
    history = History(tmp_path / "prices.db")
    history.track("panvel", urls, NOW)
    clock[0] -= timedelta(seconds=30)
    monkeypatch.setattr(cli, "datetime", Clock)
    monkeypatch.setattr(cli, "Client", lambda host: client(dict.fromkeys(urls, PAGES["panvel-discount"])))
    cli.run(history, ["panvel"])
    assert [(r["day"], r["ok"]) for r in history.days()] == [("2026-12-23", 5)]
    assert cli.unhealthy(history, ["panvel"], 80) == []


def test_page_says_what_the_history_says() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-partner"])
    history.track("panvel", [URL], NOW)
    history.track("epoca", ["https://www.epocacosmeticos.com.br/x/p"], NOW)
    evil = changed(offers, store="epoca", price=Decimal("113.05"), name="<script>alert(1)</script>")
    history.save("panvel", URL, NOW, Verdict.OK, offers)
    history.save("epoca", "https://www.epocacosmeticos.com.br/x/p", NOW, Verdict.OK, evil)
    html = page.render(history)
    assert "Of 1 products on sale in two or more stores, 0 have different sellers" in html
    assert "R$ 113.05" in html and "R$ 119.00" in html and "5.0%" in html and "2 of 2" in html
    assert "<script" not in html and "No price or stock has changed" in html
    # On the next day only one store answers: yesterday's price is not compared with today's.
    history.save("panvel", URL, NOW + timedelta(days=1), Verdict.OK, offers)
    history.save("epoca", "https://www.epocacosmeticos.com.br/x/p", NOW + timedelta(days=1), Verdict.BLOCKED, [], 403)
    html = page.render(history)
    assert "No product was on sale in two or more stores" in html and "1 blocked" in html and "1 of 2" in html


def test_sizes_that_change_together_are_one_change_on_the_page() -> None:
    history = History(":memory:")
    url = "https://www.dafiti.com.br/x-1.html"
    offers = STORES["dafiti"].read(PAGES["dafiti-sizes"])
    history.track("dafiti", [url], NOW)
    history.save("dafiti", url, NOW, Verdict.OK, offers)
    cheaper = [replace(o, price=o.price - 1) if o.price else o for o in offers]
    history.save("dafiti", url, NOW + timedelta(days=1), Verdict.OK, cheaper)
    assert len(history.changes()) > 1
    assert "1 change since Dec 22, 2026" in page.render(history)


def test_one_size_that_sells_out_is_not_the_whole_product() -> None:
    """Seen at Dafiti on Dec 24, 2026: size M sold out, and the page showed the blouse as sold out."""
    history = History(":memory:")
    url = "https://www.dafiti.com.br/x-1.html"
    offers = STORES["dafiti"].read(PAGES["dafiti-sizes"])
    assert [(o.variant, o.in_stock) for o in offers] == [("P", True), ("M", True), ("G", True)]
    history.track("dafiti", [url], NOW)
    history.save("dafiti", url, NOW, Verdict.OK, offers)
    # The store has no button, and so no name, for a size that is not on sale.
    gone = replace(offers[1], in_stock=False, price=None, seller=None, variant=None)
    history.save("dafiti", url, NOW + timedelta(days=1), Verdict.OK, [offers[0], gone, offers[2]])
    assert [(r["variant"], r["in_stock"]) for r in history.changes()] == [("M", 0)]
    assert "Size or option: M<" in page.render(history)


def test_the_chart_draws_only_the_days_with_a_price() -> None:
    history, noon = History(":memory:"), NOW + timedelta(hours=12)
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    history.track("panvel", [URL, f"{URL}1"], noon)
    # Only the last good reading of a day counts.
    history.save("panvel", URL, noon - timedelta(hours=1), Verdict.OK, changed(offers, price=Decimal(500)))
    sold_out = changed(offers, in_stock=False, price=None, seller=None)
    full, half = changed(offers, price=Decimal(100)), changed(offers, price=Decimal(50))
    days: list[list[Offer]] = [full, [], half, sold_out, full]
    for i, found in enumerate(days):
        history.save("panvel", URL, noon + timedelta(days=i), Verdict.OK if found else Verdict.BLOCKED, found)
        history.save("panvel", f"{URL}1", noon + timedelta(days=i), Verdict.OK, offers)
    html = page.render(history)
    assert "Of 2 products on sale, 1 changed price between Dec 23, 2026 and Dec 27, 2026" in html
    assert html.count("<figure>") == 1 and "Lowest R$ 50.00, highest R$ 100.00" in html
    assert 'd="M0.00 10.3H60.00M120.00 53.1H180.00M240.00 10.3H300.00"' in html
    titles = ["23, 2026: R$ 100.00", "24, 2026: no price read", "25, 2026: R$ 50.00", "26, 2026: sold out"]
    assert all(f"<title>Dec {title}</title>" in html for title in titles)


def test_the_chart_has_the_products_that_moved_the_most(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(page, "CHART_DAYS", 3)
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    for i in range(8):
        name = changed(offers, name=f"<b>Soap {i}</b>")
        # The last one moved the most of all, but before the days of the chart.
        for day, price in enumerate([100, 100, 100 + i, 100] if i < 7 else [900, 100, 100, 100]):
            found = changed(name, price=Decimal(price))
            history.save("panvel", f"{URL}{i}", NOW + timedelta(days=day, hours=12), Verdict.OK, found)
    html = page.render(history)
    charts = html[html.index('<div class="charts">') : html.index("The same product in different stores")]
    order = [charts.index(f"&lt;b&gt;Soap {i}&lt;/b&gt;") for i in (6, 5, 4, 3, 2, 1)]
    assert order == sorted(order) and charts.count("<figure>") == 6 and "<b>Soap" not in charts
    assert "8 products on sale, 6 changed price between Dec 24, 2026 and Dec 26, 2026" in html


def site(answers: dict[str, httpx.Response]) -> tuple[list[str], Callable[[str], Client]]:
    asked: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(request.url.path)
        return answers[request.url.path]

    return asked, lambda host: Client(host, transport=httpx.MockTransport(answer), sleep=lambda _: None)


def refusal(name: str) -> httpx.Response:
    saved = BLOCKS[name]
    return httpx.Response(saved["status"], headers=saved["headers"], text=saved["excerpts"])


def test_radar_stops_at_a_refused_robots_txt() -> None:
    asked, make = site({"/robots.txt": refusal("datadome")})
    seen = visit("etsy", make)
    assert asked == ["/robots.txt"] and seen.url.endswith("/robots.txt")
    assert (seen.page.diagnosis.verdict, seen.page.diagnosis.acted) == (Verdict.CHALLENGE, "datadome")


def test_radar_reads_the_front_page_only_when_allowed() -> None:
    robots = httpx.Response(200, text=ROBOTS)
    asked, make = site({"/robots.txt": robots, "/": refusal("perimeterx")})
    seen = visit("wayfair", make)
    assert asked == ["/robots.txt", "/"] and seen.page.diagnosis.acted == "human (perimeterx)"

    asked, make = site({"/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /\n")})
    assert visit("wayfair", make).page.diagnosis.verdict is Verdict.FETCH_ERROR and asked == ["/robots.txt"]
    asked, make = site({"/robots.txt": httpx.Response(404)})
    assert visit("wayfair", make).page.diagnosis.verdict is Verdict.FETCH_ERROR and asked == ["/robots.txt"]


def test_page_shows_the_radar_and_what_changed() -> None:
    history = History(":memory:")
    history.track("panvel", [URL], NOW)
    history.save("panvel", URL, NOW, Verdict.OK, STORES["panvel"].read(PAGES["panvel-discount"]))
    assert "Which protection answers?" not in page.render(history)

    def seen(name: str, block: str) -> Visit:
        saved = BLOCKS[block]
        result = diagnose(saved["status"], saved["headers"], saved["cookies"], saved["excerpts"])
        return Visit(name, f"https://{SITES[name]}/", Page(saved["status"], "", result))

    history.save_visit(seen("wayfair", "perimeterx"), NOW)
    history.save_visit(seen("zara", "akamai-challenge-200"), NOW)
    html = page.render(history)
    assert "2 of 2 stores refused or challenged a plain HTTP client on Dec 22, 2026.</p>" in html
    assert "Challenge by HUMAN (PerimeterX) — captcha" in html and "Challenge by Akamai — redirect" in html

    history.save_visit(seen("wayfair", "normal-page-two-protections"), NOW + timedelta(days=1))
    history.save_visit(seen("zara", "akamai-challenge-200"), NOW + timedelta(days=1))
    html = page.render(history)
    assert "1 of 2 stores refused" in html and "1 changed since the visit before" in html
    assert "Challenge by HUMAN (PerimeterX) — captcha</small>" in html and "Before, on Dec 22, 2026 at " in html
    assert "HUMAN (PerimeterX), Akamai" in html


def test_the_map_puts_each_store_in_the_group_of_its_latest_result() -> None:
    history = History(":memory:")
    epoca = "https://www.epocacosmeticos.com.br/x/p"
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    history.track("panvel", [URL, f"{URL}1"], NOW)
    history.track("epoca", [epoca], NOW)
    history.save("panvel", URL, NOW, Verdict.OK, offers, 200, None, ["akamai bot manager"])
    history.save("panvel", f"{URL}1", NOW, Verdict.LAYOUT_CHANGED, [], 200)
    history.save("epoca", epoca, NOW, Verdict.OK, changed(offers, store="epoca"))

    def seen(name: str, block: str, when: datetime) -> None:
        saved = BLOCKS[block]
        result = diagnose(saved["status"], saved["headers"], saved["cookies"], saved["excerpts"])
        history.save_visit(Visit(name, f"https://{SITES[name]}/", Page(saved["status"], "", result)), when)

    def groups() -> dict[str, str]:
        parts = page._coverage(history.days(), history).split('<section class="')[1:]
        return {part.split('"')[0]: part for part in parts}

    seen("wayfair", "perimeterx", NOW)
    seen("zara", "akamai-challenge-200", NOW)
    assert "in 2 of the 4 stores" in page.render(history)
    assert set(groups()) == {"read", "mid"}
    assert "<b>2</b>" in groups()["read"] and "1 of 2 products</small><small>Akamai present" in groups()["read"]
    assert "Wayfair<small>HUMAN (PerimeterX) — captcha</small>" in groups()["mid"]

    assert groups()["read"].index("Época") < groups()["read"].index("Panvel")

    # The next day: a store that read nothing leaves the first group, and only the latest visit of a site counts.
    later = NOW + timedelta(days=1)
    history.save("panvel", URL, later, Verdict.OK, offers)
    history.save("epoca", epoca, later, Verdict.BLOCKED, [], 403)
    seen("wayfair", "normal-page-two-protections", later)
    assert "in 1 of the 4 stores" in page.render(history)
    assert "Wayfair" in groups()["open"] and "Wayfair" not in groups()["mid"] and "Zara" in groups()["mid"]
    assert "Época Cosméticos<small>No product read on Dec 23, 2026" in groups()["none"]


def test_two_visits_on_one_day_are_both_shown() -> None:
    history = History(":memory:")
    for block, hours in (("perimeterx", 0), ("normal-page-two-protections", 1)):
        saved = BLOCKS[block]
        result = diagnose(saved["status"], saved["headers"], saved["cookies"], saved["excerpts"])
        visit = Visit("wayfair", "https://www.wayfair.com/", Page(saved["status"], "", result))
        history.save_visit(visit, datetime(2026, 12, 22, 15 + hours, 5, tzinfo=UTC))
    html = page._radar(history.visits())
    assert "0 of 1 stores refused" in html and "1 changed since the visit before" in html
    assert "Before, on Dec 22, 2026 at 12:05: Challenge by HUMAN (PerimeterX) — captcha" in html
    assert html.count("<i class=") == 2 and "Dec 22, 2026 at 13:05: Normal page" in html


def test_every_site_and_protection_has_a_name_on_the_page() -> None:
    assert set(page.SITES) == set(SITES) and set(page.PROTECTIONS) == {p.name for p in PROTECTIONS}


def test_page_compares_the_cheapest_and_the_dearest_of_three_stores(monkeypatch: pytest.MonkeyPatch) -> None:
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    history = History(":memory:")
    for store, price, seller in (("panvel", "90", "A"), ("epoca", "100", "B"), ("drogariasp", "80", "A")):
        history.track(store, [URL], NOW)
        history.save(store, URL, NOW, Verdict.OK, changed(offers, price=Decimal(price), card_price=None, seller=seller))
    html = page.render(history)
    assert "Of 1 products on sale in two or more stores, 1 have different sellers" in html
    assert "R$ 80.00" in html and "R$ 100.00" in html and "R$ 90.00" not in html and "20.0%" in html

    (pair,) = page._pairs(history, "2026-12-22")
    assert (pair.low["store"], pair.high["store"], pair.same_seller) == ("drogariasp", "epoca", False)
    monkeypatch.setattr(page, "MAX_PAIRS", 0)
    assert "The 0 widest differences of 1 are listed" in page.render(history)


def test_one_seller_written_in_two_ways_is_one_seller() -> None:
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    history = History(":memory:")
    for store, seller in (("panvel", "Kassio Perfumaria"), ("drogariasp", "KÁSSIO  PERFUMARIA")):
        history.track(store, [URL], NOW)
        history.save(store, URL, NOW, Verdict.OK, changed(offers, seller=seller))
    html = page.render(history)
    assert "0 have different sellers" in html and "Sold by KÁSSIO  PERFUMARIA, in both" in html
    history.save("drogariasp", URL, NOW, Verdict.OK, changed(offers, seller="Bisturi"))
    assert "1 have different sellers" in page.render(history)
