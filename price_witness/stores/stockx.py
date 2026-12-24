"""StockX. Witnesses: the JSON-LD Product (with per-size AggregateOffer) and the h1 + style-id on display.

StockX is a marketplace for resellers — prices are in USD, one offer per shoe size.
The JSON-LD ``sku`` is an internal UUID; the product's style id (e.g. ``DD1391-100``) is
shown on the page and used as the SKU here.  Each size is a variant.
"""

import re

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import available, field, gtin as check_gtin, json_ld, number

STYLE_ID = re.compile(r"(?=[A-Z0-9]*[A-Z])[A-Z0-9]{2,}-[A-Z0-9]+")


def _usd(offer: dict) -> None:
    if field(offer, "priceCurrency", str) != "USD":
        raise LayoutChanged(f"unexpected currency {offer['priceCurrency']!r}")


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")

    name = " ".join(field(product, "name", str).split())

    h1 = page.css("h1")
    if not h1:
        raise LayoutChanged("no h1")
    h1_text = " ".join("".join(h1[0].xpath(".//text()").getall()).split())
    if name not in h1_text and h1_text not in name:
        raise LayoutChanged(f"name disagrees: {name!r} and {h1_text!r}")

    aggregate = field(product, "offers", dict)
    if aggregate.get("@type") != "AggregateOffer":
        raise LayoutChanged(f"expected AggregateOffer, got {aggregate.get('@type')!r}")

    _usd(aggregate)

    style_id = None
    for el in page.xpath("//*[not(self::script)]//text()").getall():
        m = STYLE_ID.search(el.strip())
        if m:
            style_id = m.group()
            break
    if not style_id:
        raise LayoutChanged("style id not found on the page")

    product_gtin = check_gtin(product.get("gtin", ""))

    sub_offers = field(aggregate, "offers", list)
    if not sub_offers:
        raise LayoutChanged("no size offers")

    in_stock_prices = [
        o["price"] for o in sub_offers
        if isinstance(o, dict) and "InStock" in str(o.get("availability", ""))
        and isinstance(o.get("price"), (int, float))
    ]
    low = aggregate.get("lowPrice")
    high = aggregate.get("highPrice")
    if isinstance(low, (int, float)) and isinstance(high, (int, float)) and in_stock_prices:
        if min(in_stock_prices) != low:
            raise LayoutChanged(f"lowPrice {low} but cheapest in-stock is {min(in_stock_prices)}")
        if max(in_stock_prices) != high:
            raise LayoutChanged(f"highPrice {high} but dearest in-stock is {max(in_stock_prices)}")

    results: list[Offer] = []
    for offer in sub_offers:
        if not isinstance(offer, dict) or offer.get("@type") != "Offer":
            raise LayoutChanged(f"sub-offer is not an Offer: {str(offer)[:60]}")
        in_stock = available(offer.get("availability"))
        _usd(offer)
        price = number(offer.get("price")) if in_stock else None
        size = offer.get("description", "")
        variant_gtin = check_gtin(offer.get("gtin", ""))

        results.append(
            Offer(
                store="stockx",
                sku=style_id,
                name=name,
                in_stock=in_stock,
                price=price,
                seller="StockX",
                gtin=variant_gtin or product_gtin,
                variant=size or None,
            )
        )

    if not results:
        raise LayoutChanged("no offers extracted")

    return results
