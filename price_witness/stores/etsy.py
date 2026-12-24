"""Etsy. Witnesses: the JSON-LD Product and the buy-box price on display.

Etsy is a marketplace: the seller is the brand name from the JSON-LD.
Prices are in BRL but formatted with a decimal point (``BRL 237.03``), not the Brazilian comma.
The JSON-LD ``priceCurrency`` is ``BRL``.

There is no Pix / card distinction.  Variations (colour, personalisation) change the price
but the JSON-LD carries the base price; the display price (``[data-buy-box-region="price"]``)
shows the same base price.
"""

import re

from decimal import Decimal

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, field, json_ld, number, text_of

DISPLAY_PRICE = re.compile(r"BRL\s+([\d,]+\.\d{2})")


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")

    name = " ".join(field(product, "name", str).split())

    h1 = page.css("h1[data-buy-box-listing-title]")
    if not h1:
        h1 = page.css("h1")
    if h1:
        h1_text = " ".join(text_of(h1[0]).split())
        if name not in h1_text and h1_text not in name:
            raise LayoutChanged(f"name disagrees: {name!r} and {h1_text!r}")

    offer = field(product, "offers", dict)
    in_stock = available(offer.get("availability"))
    sku = field(product, "sku", str)

    brand = product.get("brand")
    seller_name = brand.get("name") if isinstance(brand, dict) else None
    if not seller_name:
        raise LayoutChanged("brand/seller name not found")

    price_region = page.css("[data-buy-box-region='price']")

    if in_stock:
        if field(offer, "priceCurrency", str) != "BRL":
            raise LayoutChanged(f"unexpected currency {offer['priceCurrency']!r}")
        price = number(offer.get("price"))

        if not price_region:
            raise LayoutChanged("no price region on display")
        raw = text_of(price_region[0])
        m = DISPLAY_PRICE.search(raw)
        if not m:
            raise LayoutChanged(f"no price in display: {raw[:60]!r}")
        shown = Decimal(m.group(1).replace(",", ""))
        agree("price", price, shown)
        seller = seller_name
    else:
        if price_region:
            raise LayoutChanged("sold out, with a price on display")
        price = None
        seller = None

    return [
        Offer(
            store="etsy",
            sku=sku,
            name=name,
            in_stock=in_stock,
            price=price,
            seller=seller,
        )
    ]
