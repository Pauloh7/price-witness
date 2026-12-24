"""Magazine Luiza. Witnesses: the JSON-LD and the prices on display (data-testid elements).

The JSON-LD price is the Pix/cash price. Magazine Luiza is a marketplace; the seller is in a data-testid label.
No GTIN in the JSON-LD.
"""

import re

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, field, json_ld, only, reais, text_of

SELLER = re.compile(r"Vendido e entregue por (.+)|Vendido por (.+?) e entregue por .+")


def _seller(page: Selector) -> str:
    labels = page.css("[data-testid=seller-label]")
    if not labels:
        raise LayoutChanged("seller label not found")
    text = text_of(labels[0])
    match = SELLER.fullmatch(text)
    if not match:
        raise LayoutChanged(f"seller text not recognised: {text[:80]!r}")
    return (match[1] or match[2] or "").strip()


def _price_text(page: Selector, testid: str) -> str:
    found = page.css(f"[data-testid={testid}]")
    if not found:
        raise LayoutChanged(f"{testid} not found")
    return text_of(found[0])


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")
    offer = field(product, "offers", dict)
    in_stock = available(offer.get("availability"))
    name = " ".join(field(product, "name", str).split())
    agree("name", name, text_of(only(page.css("h1"), "h1")))

    has_price = bool(page.css("[data-testid=price-value]"))
    has_seller = bool(page.css("[data-testid=seller-label]"))

    if in_stock:
        price = reais(offer)
        shown = brl(_price_text(page, "price-value"))
        agree("price", price, shown)
        seller = _seller(page)
    else:
        if has_price:
            raise LayoutChanged("sold out, with a price on display")
        if has_seller:
            raise LayoutChanged("sold out, with a seller label")
        price = None
        seller = None

    return [
        Offer(
            store="magalu",
            sku=field(product, "sku", str),
            name=name,
            in_stock=in_stock,
            price=price,
            seller=seller,
        )
    ]
