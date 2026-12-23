"""The stores the monitor reads: where each one lists its products, and how to read a product page."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from price_witness.models import Offer
from price_witness.stores import carrefour, dafiti, decathlon, drogariasp, epoca, kabum, panvel


@dataclass(frozen=True)
class Store:
    host: str
    sitemap: str
    product_url: re.Pattern[str]
    read: Callable[[str], list[Offer]]
    # In a sitemap index, which children list products.
    children: re.Pattern[str] = re.compile(r"product")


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
}
