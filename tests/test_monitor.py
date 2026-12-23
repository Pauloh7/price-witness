import random
from datetime import UTC, datetime

import httpx
import pytest

from price_witness import cli
from price_witness.cli import main
from price_witness.collect import collect, product_urls, read_page
from price_witness.fetch import Client, RobotsDenied
from price_witness.history import History
from price_witness.models import LayoutChanged, Verdict
from price_witness.pairs import suggest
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


def test_a_block_does_not_change_what_was_known() -> None:
    history = History(":memory:")
    for store, name, url in (("panvel", "panvel-discount", URL), ("epoca", "epoca-marketplace", "e")):
        history.save(store, url, NOW, Verdict.OK, STORES[store].read(PAGES[name]), 200)
    assert history.same_product() == []
    history.db.execute("UPDATE offer SET gtin = '07896083400607'")
    before = [[tuple(r) for r in rows] for _, rows in history.same_product()]
    history.save("panvel", URL, NOW, Verdict.CHALLENGE, [], 403, "datadome")
    assert before and [[tuple(r) for r in rows] for _, rows in history.same_product()] == before
    assert ("panvel", "challenge", "datadome", 1) in [tuple(r) for r in history.summary()]


def test_a_failure_cannot_be_stored_as_an_offer() -> None:
    history = History(":memory:")
    offers = STORES["panvel"].read(PAGES["panvel-discount"])
    for verdict, found in ((Verdict.OK, []), (Verdict.BLOCKED, offers)):
        with pytest.raises(ValueError):
            history.save("panvel", URL, NOW, verdict, found)


def test_pairs_come_from_the_words_and_are_used_once() -> None:
    first = ["https://a/panvel/creme-dental-elmex-sensitive-110g/p-1", "https://a/panvel/shampoo-seda-325ml/p-2"]
    second = ["https://b/creme-dental-elmex-sensitive-110g/p", "https://b/elmex-sensitive-creme-dental-110g/p"]
    assert [a for a, _ in suggest(first, second, 10)] == first[:1]


def test_command_line_from_the_sitemap_to_the_report(tmp_path, capsys, monkeypatch) -> None:
    """Two stores sell the same barcode; a third one answers every request with a challenge."""
    pages = {}
    code = "8411061081006"
    for name, page, path in (("panvel", "panvel-discount", "a/p-1"), ("epoca", "epoca-size-sold-out", "a/p")):
        store = STORES[name]
        pages[store.sitemap] = f"<loc>https://{store.host}/product_1.xml</loc>"
        pages[f"https://{store.host}/product_1.xml"] = f"<loc>https://{store.host}/{path}</loc>"
        pages[f"https://{store.host}/{path}"] = PAGES[page].replace("7896083400607", code)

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
