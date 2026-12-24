"""Pichau. Witnesses: the JSON-LD and the prices on display (MUI classes).

The JSON-LD price is the card price. The Pix price (15% off) is on display in a separate element.
Not a marketplace: Pichau is always the seller.
"""

import re
from decimal import Decimal

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, field, gtin, json_ld, number, only, text_of

SELLER = "Pichau"
PIX_PRICE = re.compile(r"price_vista")
CARD_PRICE = re.compile(r"price_total")


def _by_class(page: Selector, pattern: re.Pattern[str], what: str) -> Decimal:
    found = [el for el in page.css("div") if any(pattern.search(c) for c in el.attrib.get("class", "").split())]
    text = text_of(only(found, what))
    return brl(text)


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")
    offer = field(product, "offers", dict)
    in_stock = available(offer.get("availability"))
    name = " ".join(field(product, "name", str).split())
    agree("name", name, text_of(only(page.css("h1"), "h1")))

    has_pix = any(PIX_PRICE.search(c) for el in page.css("div") for c in el.attrib.get("class", "").split())
    has_card = any(CARD_PRICE.search(c) for el in page.css("div") for c in el.attrib.get("class", "").split())

    if in_stock:
        card_ld = number(offer.get("price"))
        if field(offer, "priceCurrency", str) != "BRL":
            raise LayoutChanged(f"unexpected currency {offer['priceCurrency']!r}")
        card_shown = _by_class(page, CARD_PRICE, "card price")
        agree("card price", card_ld, card_shown)
        pix = _by_class(page, PIX_PRICE, "pix price")
        if pix >= card_shown:
            raise LayoutChanged(f"pix {pix} is not less than card {card_shown}")
        price, card_price = pix, card_shown
    else:
        if has_pix or has_card:
            raise LayoutChanged("sold out, with prices on display")
        price, card_price = None, None

    return [
        Offer(
            store="pichau",
            sku=field(product, "sku", str),
            name=name,
            in_stock=in_stock,
            price=price,
            card_price=card_price,
            seller=SELLER if in_stock else None,
            gtin=gtin(product.get("gtin")),
        )
    ]
