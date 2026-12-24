"""The stores the monitor reads: where each one lists its products, and how to read a product page."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from price_witness.models import Offer
from price_witness.stores import (
    adidas,
    carrefour,
    dafiti,
    decathlon,
    drogariasp,
    epoca,
    etsy,
    kabum,
    magalu,
    nike,
    panvel,
    pichau,
    stockx,
    terabyte,
    zara,
)


@dataclass(frozen=True)
class Store:
    host: str
    sitemap: str
    product_url: re.Pattern[str]
    read: Callable[[str], list[Offer]]
    # In a sitemap index, which children list products.
    children: re.Pattern[str] = re.compile(r"product")
    # False when the reader was only tried on pages built by hand: no page of the store went through the client yet.
    collected: bool = True


STORES = {
    "panvel": Store("www.panvel.com", "https://www.panvel.com/sitemap.xml", re.compile(r"/p-\d+$"), panvel.read),
    "epoca": Store(
        "www.epocacosmeticos.com.br", "https://www.epocacosmeticos.com.br/sitemap.xml", re.compile(r"/p$"), epoca.read
    ),
    "drogariasp": Store(
        "www.drogariasaopaulo.com.br",
        "https://www.drogariasaopaulo.com.br/sitemap.xml",
        re.compile(r"/p$"),
        drogariasp.read,
    ),
    "carrefour": Store(
        "www.carrefour.com.br", "https://www.carrefour.com.br/sitemap.xml", re.compile(r"/p$"), carrefour.read
    ),
    "decathlon": Store(
        "www.decathlon.com.br", "https://www.decathlon.com.br/sitemap.xml", re.compile(r"/p$"), decathlon.read
    ),
    "kabum": Store(
        "www.kabum.com.br",
        "https://www.kabum.com.br/sitemap.xml",
        re.compile(r"/produto/\d+"),
        kabum.read,
        re.compile(r"/sitemap/(hardware|perifericos|computadores)\.xml$"),
    ),
    "dafiti": Store(
        "www.dafiti.com.br",
        "https://www.dafiti.com.br/sitemap_DFT.xml",
        re.compile(r"-\d+\.html$"),
        dafiti.read,
        re.compile(r"dft_br_sitemap_\d+\.xml$"),
    ),
    "terabyte": Store(
        "www.terabyteshop.com.br",
        "https://www.terabyteshop.com.br/sitemap.xml",
        re.compile(r"/produto/\d+"),
        terabyte.read,
        collected=False,
    ),
    "pichau": Store(
        "www.pichau.com.br",
        "https://www.pichau.com.br/sitemap.xml",
        re.compile(r"pichau\.com\.br/[a-z].*[a-z]$"),
        pichau.read,
        collected=False,
    ),
    "magalu": Store(
        "www.magazineluiza.com.br",
        "https://www.magazineluiza.com.br/sitemap.xml",
        re.compile(r"/p/\d+/"),
        magalu.read,
        collected=False,
    ),
    "nike": Store(
        "www.nike.com.br",
        "https://www.nike.com.br/sitemap.xml",
        re.compile(r"-\d+\.html"),
        nike.read,
        collected=False,
    ),
    "zara": Store(
        "www.zara.com",
        "https://www.zara.com/br/pt/sitemap.xml",
        re.compile(r"-p\d+\.html"),
        zara.read,
        collected=False,
    ),
    "adidas": Store(
        "www.adidas.com.br",
        "https://www.adidas.com.br/sitemap.xml",
        re.compile(r"/\w+\.html$"),
        adidas.read,
        collected=False,
    ),
    "etsy": Store(
        "www.etsy.com",
        "https://www.etsy.com/sitemap.xml",
        re.compile(r"/listing/\d+/"),
        etsy.read,
        collected=False,
    ),
    "stockx": Store(
        "stockx.com",
        "https://stockx.com/sitemap.xml",
        re.compile(r"stockx\.com/[a-z].*[a-z]$"),
        stockx.read,
        collected=False,
    ),
}
