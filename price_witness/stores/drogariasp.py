"""Drogaria São Paulo, a pharmacy chain that is also a marketplace.

Witnesses: the page's own state (skuJson), the schema.org tags and the price on display. In a sold-out product the state
has a price of R$ 9,999,876.00 and a seller, and the words "Produto Esgotado" are in every page, hidden: none of these
is used.
"""

import json
import re
from decimal import Decimal
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, field, gtin, number, only, text_of

STATE = re.compile(r"var skuJson_0 = (?=\{)")
EVENT = re.compile(r"vtex\.events\.addData\((?=\{)")


def _json(html: str, start: re.Pattern[str], what: str) -> dict[str, Any]:
    match = only(list(start.finditer(html)), what)
    try:
        result, _ = json.JSONDecoder().raw_decode(html, match.end())
    except json.JSONDecodeError:
        raise LayoutChanged(f"{what} is not valid JSON") from None
    if not isinstance(result, dict):
        raise LayoutChanged(f"{what} is not an object")
    return result


def _barcode(event: dict[str, Any], tags: Selector) -> str | None:
    code = field({"code": only(field(event, "productEans", list), "barcode")}, "code", str)
    tagged = tags.xpath(".//meta[@itemprop='gtin13']/@content").getall()
    # The tag is only there when the code has 13 digits.
    agree("barcode", [code] if len(code) == 13 else [], tagged)
    return gtin(code)


def read(html: str) -> list[Offer]:
    page = Selector(html)
    state = _json(html, STATE, "skuJson")
    item = only(field(state, "skus", list), "sku")
    tags = only(page.xpath("//*[@itemtype='http://schema.org/Product']"), "schema.org product")

    sku = str(field(item, "sku", int))
    agree("sku", [sku], tags.xpath("./meta[@itemprop='sku']/@content").getall())
    name = " ".join(field(state, "name", str).split())
    # When one of the names starts with the other, the page shows the longer one. Otherwise it shows both.
    option = " ".join(field(item, "skuname", str).split())
    longer, shorter = max(name, option, key=len), min(name, option, key=len)
    title = longer if longer.startswith(shorter) else f"{name} - {option}"
    agree("name", {title}, {text_of(x) for x in page.css(".productName")})

    in_stock = field(item, "available", bool)
    agree("stock", in_stock, field(state, "available", bool))
    offer = only(tags.xpath(".//*[@itemtype='http://schema.org/Offer']"), "schema.org offer")
    stated = only(offer.xpath(".//link[@itemprop='availability']/@href").getall(), "availability")
    agree("stock", in_stock, available(stated))

    tagged = offer.xpath(".//meta[@itemprop='price']/@content").getall()
    shown = [brl(text_of(x)) for x in page.css("strong.skuBestPrice, strong.skuPrice")]
    sellers = [text_of(x) for x in page.css(".seller-name a")]
    price = seller = None
    if in_stock:
        price = Decimal(field(item, "bestPrice", int)) / 100
        # Always equal in the pages seen. If they part, one may be a price with a condition.
        agree("price at once", item["bestPrice"], field(item, "spotPrice", int))
        agree("price", price, number(only(tagged, "price tag")))
        agree("price on display", {price}, set(shown))
        seller = " ".join(field(item, "seller", str).split())
        agree("seller", [seller], sellers)
    else:
        agree("price tag", [], tagged)
        agree("price on display", [], shown)
        agree("seller", [], sellers)
    return [
        Offer(
            store="drogariasp",
            sku=sku,
            name=name,
            in_stock=in_stock,
            price=price,
            seller=seller,
            gtin=_barcode(_json(html, EVENT, "page event"), tags),
        )
    ]
