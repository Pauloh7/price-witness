"""One visit a day to each store, to see who answers: the store or its bot protection."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from price_witness.fetch import Client, Page

SITES = {
    "adidas": "www.adidas.com.br",
    "carrefour": "www.carrefour.com.br",
    "casasbahia": "www.casasbahia.com.br",
    "chewy": "www.chewy.com",
    "etsy": "www.etsy.com",
    "leroymerlin": "www.leroymerlin.com.br",
    "magalu": "www.magazineluiza.com.br",
    "netshoes": "www.netshoes.com.br",
    "nike": "www.nike.com.br",
    "pichau": "www.pichau.com.br",
    "stockx": "stockx.com",
    "terabyte": "www.terabyteshop.com.br",
    "walmart": "www.walmart.com",
    "wayfair": "www.wayfair.com",
    "zara": "www.zara.com",
}


@dataclass(frozen=True)
class Visit:
    site: str
    url: str
    page: Page


def visit(site: str, client: Callable[[str], Client] = Client) -> Visit:
    with client(SITES[site]) as http:
        url, page = http.front()
    return Visit(site, url, page)


def visit_all(client: Callable[[str], Client] = Client) -> list[Visit]:
    with ThreadPoolExecutor(len(SITES)) as pool:
        return list(pool.map(lambda site: visit(site, client), SITES))
