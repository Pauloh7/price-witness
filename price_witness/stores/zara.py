"""Zara. Witnesses: the JSON-LD ProductGroup (with per-variant offers) and ``zara.analyticsData`` (mainPrice).

Zara uses ProductGroup, not Product: each colour and size is a variant with its own availability.
Not a marketplace. No Pix discount.
"""

import json
import re
from decimal import Decimal
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import available, field, number, only, text_of

ANALYTICS = re.compile(r"zara\.analyticsData\s*=\s*(\{.*?\})\s*;", re.DOTALL)


def _analytics_price(page: Selector) -> Decimal:
    for script in page.xpath("//script[not(@src)]/text()").getall():
        match = ANALYTICS.search(script)
        if match:
            try:
                data = json.loads(match[1])
            except json.JSONDecodeError:
                continue
            price = data.get("mainPrice")
            if price is not None:
                return number(price)
    raise LayoutChanged("zara.analyticsData.mainPrice not found")


def read(html: str) -> list[Offer]:
    page = Selector(html)

    groups = []
    for script in page.xpath("//script[@type='application/ld+json']/text()").getall():
        try:
            data = json.loads(script, strict=False)
        except json.JSONDecodeError:
            raise LayoutChanged("a JSON-LD block is not valid JSON") from None
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get("@type") == "ProductGroup":
                groups.append(item)
    group: dict[str, Any] = only(groups, "JSON-LD ProductGroup")

    group_name = " ".join(field(group, "name", str).split())
    h1_text = text_of(only(page.css("h1"), "h1"))
    if group_name != h1_text:
        raise LayoutChanged(f"name disagrees: {group_name!r} and {h1_text!r}")

    analytics_price = _analytics_price(page)

    variants = field(group, "hasVariant", list)
    if not variants:
        raise LayoutChanged("no variants")

    offers: list[Offer] = []
    for variant in variants:
        if not isinstance(variant, dict) or variant.get("@type") != "Product":
            raise LayoutChanged(f"variant is not a Product: {str(variant)[:60]}")
        offer = field(variant, "offers", dict)
        in_stock = available(offer.get("availability"))
        price = number(offer.get("price")) if in_stock else None
        if price is not None and price != analytics_price:
            raise LayoutChanged(f"variant price {price} != analytics {analytics_price}")

        size = variant.get("size", "")
        colour = variant.get("color", "")
        label = f"{colour} {size}".strip() or None

        offers.append(
            Offer(
                store="zara",
                sku=field(variant, "sku", str),
                name=group_name,
                in_stock=in_stock,
                price=price,
                seller="Zara",
                variant=label,
            )
        )

    if not offers:
        raise LayoutChanged("no offers extracted")

    display = page.css(".price-current__amount")
    any_in_stock = any(o.in_stock for o in offers)
    if display and not any_in_stock:
        raise LayoutChanged("display price present but no variant is in stock")
    if any_in_stock and not display:
        raise LayoutChanged("variant in stock but no display price")

    return offers
