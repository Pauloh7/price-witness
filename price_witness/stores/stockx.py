"""StockX. Witnesses: the lowest price of the JSON-LD AggregateOffer and its cheapest size; the name also in the h1.

StockX is a marketplace with one offer per size, in US dollars. Nothing else on the page confirms the stock or the
price of the sizes in between, so only the cheapest one is read. The JSON-LD ``sku`` is an internal UUID; the style id
on display (``DD1391-100``) is used instead.
"""

import re
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, field, gtin, json_ld, number, only, text_of

STYLE_ID = re.compile(r"(?=[A-Z0-9]*[A-Z])[A-Z0-9]{2,}-[A-Z0-9]+")


def _usd(offer: Any) -> None:
    if field(offer, "priceCurrency", str) != "USD":
        raise LayoutChanged(f"unexpected currency {offer['priceCurrency']!r}")


def _style_id(page: Selector) -> str:
    for text in page.xpath("//*[not(self::script)]/text()").getall():
        if match := STYLE_ID.search(text):
            return match[0]
    raise LayoutChanged("style id not found on the page")


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")
    name = " ".join(field(product, "name", str).split())
    # The h1 has no space between the model and the colour: "Nike Dunk Low Retro<span>White Black Panda".
    agree("name", name.replace(" ", ""), text_of(only(page.css("h1"), "h1")).replace(" ", ""))

    aggregate = field(product, "offers", dict)
    if aggregate.get("@type") != "AggregateOffer":
        raise LayoutChanged(f"expected AggregateOffer, got {aggregate.get('@type')!r}")
    _usd(aggregate)
    sizes = field(aggregate, "offers", list)
    if not sizes:
        raise LayoutChanged("no size offers")
    on_sale = []
    for size in sizes:
        _usd(size)
        if available(size.get("availability")):
            on_sale.append((number(size.get("price")), size))

    sku = _style_id(page)
    if not on_sale:
        return [Offer(store="stockx", sku=sku, name=name, in_stock=False, price=None, seller=None)]
    price, cheapest = min(on_sale, key=lambda x: x[0])
    agree("lowest price", number(aggregate.get("lowPrice")), price)
    return [
        Offer(
            store="stockx",
            sku=sku,
            name=name,
            in_stock=True,
            price=price,
            seller="StockX",
            gtin=gtin(cheapest.get("gtin")),
            variant=field(cheapest, "description", str) or None,
        )
    ]
