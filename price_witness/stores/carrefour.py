"""Carrefour Brazil. Witnesses: the JSON-LD and the price (or the sold-out notice) the buyer sees."""

import re
from decimal import Decimal

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, field, gtin, json_ld, only, reais, text_of

SOLD_OUT = "Ops! Infelizmente, este produto está sem estoque no momento, mas em breve estará de volta."
SELLER = re.compile(r"Vendido e entregue por (.+)|Vendido por (.+?) e entregue por .+")


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")
    offer = field(product, "offers", dict)
    in_stock, price = available(offer.get("availability")), reais(offer)
    name = " ".join(field(product, "name", str).split())
    agree("name", name, text_of(only(page.css("h1"), "h1")))

    shown = {brl(text_of(x)) for x in page.css("span.text-xl.font-bold")}
    notices = [x for x in page.css("p.text-sm") if text_of(x) == SOLD_OUT]
    if in_stock:
        agree("price", {price}, shown)
        if notices:
            raise LayoutChanged("in stock, with the sold-out notice")
    else:
        # A sold-out product comes with price 0: recording it would be a R$ 0.00 offer that never existed.
        agree("price of a sold-out product", Decimal(0), price)
        only(notices, "sold-out notice")
        if shown:
            raise LayoutChanged("sold out, with a price on display")

    sellers = {m[1] or m[2] for p in page.xpath("//p") if (m := SELLER.fullmatch(text_of(p)))}
    return [
        Offer(
            store="carrefour",
            sku=field(product, "sku", str),
            name=name,
            in_stock=in_stock,
            price=price if in_stock else None,
            seller=only(list(sellers), "seller") if in_stock else None,
            gtin=gtin(product.get("gtin")),
        )
    ]
