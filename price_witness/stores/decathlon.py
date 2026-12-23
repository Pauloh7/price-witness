"""Decathlon Brazil, one offer per size. Witnesses: the JSON-LD and the page's own state (window.pageData)."""

import json
from collections.abc import Iterator
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, field, gtin, json_ld, number, only, reais

STATE = "window.pageData="


def _items(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        if "ean" in node and "sellers" in node:
            yield node
        else:
            for value in node.values():
                yield from _items(value)
    elif isinstance(node, list):
        for value in node:
            yield from _items(value)


def _state(page: Selector) -> dict[str, dict[str, Any]]:
    script = only([s for s in page.css("script::text").getall() if STATE in s], "window.pageData")
    try:
        data, _ = json.JSONDecoder().raw_decode(script, script.index(STATE) + len(STATE))
    except json.JSONDecodeError:
        raise LayoutChanged("window.pageData is not valid JSON") from None
    return {field(item, "itemId", str): item for item in _items(data)}


def _seller(item: dict[str, Any]) -> str:
    selling = [s for s in field(item, "sellers", list) if field(s, "commertialOffer", dict).get("AvailableQuantity")]
    default = [s for s in selling if s.get("sellerDefault")]
    name: str = field(only(default or selling, "seller with stock"), "sellerName", str)
    return name


def read(html: str) -> list[Offer]:
    page = Selector(html)
    group = json_ld(page, "ProductGroup")
    state = _state(page)
    variants = {field(v, "sku", str): v for v in field(group, "hasVariant", list)}
    if not variants or len(variants) != len(group["hasVariant"]):
        raise LayoutChanged("no variants, or a repeated sku")
    agree("list of variants", sorted(variants), sorted(state))

    offers = []
    for sku, variant in variants.items():
        item, offer = state[sku], field(variant, "offers", dict)
        in_stock = available(offer.get("availability"))
        agree(f"{sku} stock", in_stock, field(item, "isAvailable", bool))
        # The JSON-LD leaves out the codes that are not 13 digits long, such as the American UPC.
        if len(field(item, "ean", str)) == 13 or variant.get("gtin13"):
            agree(f"{sku} barcode", variant.get("gtin13"), item["ean"])
        price = card = None
        if in_stock:
            price = reais(offer)
            selling = field(field(item, "sellerDefault", dict), "sellerOffer", dict)
            agree(f"{sku} price", price, number(selling.get("cashPrice")))
            card = number(field(item, "offer", dict).get("price"))
            agree(f"{sku} card price", card, number(selling.get("price")))
        offers.append(
            Offer(
                store="decathlon",
                sku=sku,
                name=field(variant, "name", str),
                in_stock=in_stock,
                price=price,
                card_price=card,
                seller=_seller(item) if in_stock else None,
                gtin=gtin(item["ean"]),
                variant=variant.get("size") or None,
            )
        )
    return offers
