"""Adidas.com.br. Witnesses: the JSON-LD and the prices on display (data-testid elements).

The JSON-LD price is the only price (no Pix vs card distinction).
Not a marketplace: adidas is always the seller. No GTIN in the JSON-LD.

The page has many ``[data-testid=main-price]`` elements (product recommendations); the
product's own price lives inside a wrapper whose class starts with
``product-description_product-price``.
"""

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import BRL, agree, available, brl, field, json_ld, only, reais, text_of

SELLER = "adidas"


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")
    offer = field(product, "offers", dict)
    avail = offer.get("availability", "")
    if isinstance(avail, str) and not avail.startswith("http"):
        avail = f"https://schema.org/{avail}"
    in_stock = available(avail)
    name = " ".join(field(product, "name", str).split())
    agree("name", name, text_of(only(page.css("[data-testid=product-title]"), "product-title")))

    pdp_prices = page.css("[class*='product-description_product-price'] [data-testid=main-price]")

    if in_stock:
        price = reais(offer)
        raw = text_of(only(pdp_prices, "PDP main-price"))
        m = BRL.search(raw)
        if not m:
            raise LayoutChanged(f"no price in display: {raw[:60]!r}")
        shown = brl(m.group())
        agree("price", price, shown)
        seller = SELLER
    else:
        if pdp_prices:
            raise LayoutChanged("sold out, with a price on display")
        price = None
        seller = None

    return [
        Offer(
            store="adidas",
            sku=field(product, "sku", str),
            name=name,
            in_stock=in_stock,
            price=price,
            seller=seller,
        )
    ]
