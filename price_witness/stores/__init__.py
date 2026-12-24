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
    shops,
    states,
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
    # In a sitemap index, which children list products. None when the sitemap is not an index and lists them itself.
    children: re.Pattern[str] | None = re.compile(r"product")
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
    "hering": Store(
        "www.hering.com.br", "https://www.hering.com.br/sitemap.xml", re.compile(r"/p$"), shops.HERING.read
    ),
    "lupo": Store("www.lupo.com.br", "https://www.lupo.com.br/sitemap.xml", re.compile(r"/products/"), shops.LUPO.read),
    "brastemp": Store(
        "www.brastemp.com.br", "https://www.brastemp.com.br/sitemap.xml", re.compile(r"/p$"), shops.BRASTEMP.read
    ),
    "consul": Store(
        "www.consul.com.br", "https://www.consul.com.br/sitemap.xml", re.compile(r"/p$"), shops.CONSUL.read
    ),
    "telhanorte": Store(
        "www.telhanorte.com.br",
        "https://www.telhanorte.com.br/sitemap.xml",
        re.compile(r"/p$"),
        shops.TELHANORTE.read,
    ),
    "boticario": Store(
        "www.boticario.com.br",
        "https://www.boticario.com.br/sitemap-index.xml",
        re.compile(r"/produto/"),
        shops.BOTICARIO.read,
        re.compile(r"/produto\.xml$"),
    ),
    "natura": Store(
        "www.natura.com.br",
        "https://www.natura.com.br/on/demandware.store/Sites-NatBrazil-Site/default/Feed-SiteMap",
        re.compile(r"/p/.+/NATBRA-\w+$"),
        shops.NATURA.read,
        children=None,
    ),
    "ultrafarma": Store(
        "www.ultrafarma.com.br",
        "https://www.ultrafarma.com.br/sitemap.xml",
        # Brands and products are in the same list, and only the brands say so.
        re.compile(r"ultrafarma\.com\.br/(?!marca/)[^/]+$"),
        shops.ULTRAFARMA.read,
        children=None,
    ),
    "motorola": Store(
        "www.motorola.com.br", "https://www.motorola.com.br/sitemap.xml", re.compile(r"/p$"), states.MOTOROLA.read
    ),
    "oceane": Store(
        "www.oceane.com.br", "https://www.oceane.com.br/sitemap.xml", re.compile(r"/p$"), states.OCEANE.read
    ),
    "polishop": Store(
        "www.polishop.com.br", "https://www.polishop.com.br/sitemap.xml", re.compile(r"/p$"), states.POLISHOP.read
    ),
    "arezzo": Store(
        "www.arezzo.com.br",
        "https://www.arezzo.com.br/sitemap.xml",
        re.compile(r"/p/\w+$"),
        states.AREZZO.read,
        re.compile(r"/PRODUCT-"),
    ),
    "renner": Store(
        "www.lojasrenner.com.br",
        "https://www.lojasrenner.com.br/sitemap.xml",
        re.compile(r"/p/.+/A-"),
        states.RENNER.read,
        re.compile(r"/detail\d+\.xml"),
    ),
    "americanas": Store(
        "www.americanas.com.br",
        "https://www.americanas.com.br/sitemap.xml",
        re.compile(r"/p$"),
        shops.AMERICANAS.read,
    ),
    "tokstok": Store(
        "www.tokstok.com.br",
        "https://www.tokstok.com.br/sitemap.xml",
        re.compile(r"/p$"),
        shops.TOKSTOK.read,
        re.compile(r"/sitemap-produtos\.xml$"),
    ),
    "rihappy": Store(
        "www.rihappy.com.br", "https://www.rihappy.com.br/sitemap.xml", re.compile(r"/p$"), shops.RIHAPPY.read
    ),
    "zonasul": Store(
        "www.zonasul.com.br",
        "https://www.zonasul.com.br/sitemap.xml",
        # Sections and products are in the same list.
        re.compile(r"/p$"),
        shops.ZONASUL.read,
        children=None,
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
