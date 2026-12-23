"""Época Cosméticos, one offer per size.

Witnesses: the page's own state (__NEXT_DATA__) and the block the page shows for each size. The meta tag with a price
is not one of them: on a product with two sizes it had the price of the one that was sold out.
"""

import json
import re
from decimal import Decimal
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, brl, field, gtin, number, only, text_of

CARD = re.compile(r"ou (R\$\s*[\d.]+,\d{2}) ")


def _seller(item: dict[str, Any]) -> dict[str, Any] | None:
    """The seller the page shows: the default one, or the only one with stock."""
    sellers = field(item, "sellers", list)
    if not sellers:
        raise LayoutChanged("a size without sellers")
    ready = [s for s in sellers if field(field(s, "commertialOffer", dict), "IsAvailable", bool)]
    if not ready:
        return None
    default = [s for s in ready if s.get("sellerDefault")]
    chosen: dict[str, Any] = only(default or ready, "seller with stock")
    return chosen


def _cash(offer: dict[str, Any]) -> Decimal:
    plans = [p for p in field(offer, "Installments", list) if field(p, "PaymentSystemName", str) == "Pix"]
    pix = only(plans, "Pix payment")
    agree("Pix instalments", 1, pix.get("NumberOfInstallments"))
    return number(pix.get("Value"))


def read(html: str) -> list[Offer]:
    page = Selector(html)
    try:
        data = json.loads(only(page.css("script#__NEXT_DATA__::text").getall(), "__NEXT_DATA__"))
        content = data["props"]["pageProps"]["data"]["ProductContent"]["content"]
    except (json.JSONDecodeError, KeyError, TypeError):
        raise LayoutChanged("__NEXT_DATA__ has no product") from None
    items = {field(item, "itemId", str): item for item in field(content, "items", list)}
    if not items or len(items) != len(content["items"]):
        raise LayoutChanged("no sizes, or a repeated sku")
    # A block that serves several sizes lists all of them, separated by spaces.
    shown_skus = page.css("[data-snapshot-sku]::attr(data-snapshot-sku)").getall()
    agree("list of sizes", set(items), {sku for skus in shown_skus for sku in skus.split()})

    offers = []
    for sku, item in items.items():
        block = page.xpath("//*[contains(concat(' ', @data-snapshot-sku, ' '), $sku)]", sku=f" {sku} ")
        name = " ".join(field(item, "nameComplete", str).split())
        agree(f"{sku} name", {name}, {text_of(x) for x in block.css("[data-product-title]")})
        shown = {brl(text_of(x)) for x in block.css("span[data-testid=price][data-variant=spot]")}
        notice = {text_of(x) for x in block.css("[data-text-out-of-stock]")}
        seller = _seller(item)
        cash = card = None
        if seller:
            cash, card = _cash(seller["commertialOffer"]), number(seller["commertialOffer"].get("Price"))
            agree(f"{sku} price on display", {cash}, shown)
            agree(f"{sku} sold-out notice", set(), notice)
            # "ou R$ 248,99 em 4x de R$ 62,24 no cartão": only there when the card price is not the Pix price.
            plans = [text_of(x) for x in block.css("[data-content-installments]")]
            stated = {brl(m[1]) for m in map(CARD.match, plans) if m}
            agree(f"{sku} card price", {card} if card != cash else set(), stated)
        else:
            agree(f"{sku} price on display", set(), shown)
            agree(f"{sku} sold-out notice", {"Produto Indisponível"}, notice)
        offers.append(
            Offer(
                store="epoca",
                sku=sku,
                name=name,
                in_stock=seller is not None,
                price=cash,
                card_price=card,
                seller=field(seller, "sellerName", str) if seller else None,
                gtin=gtin(item.get("ean")),
                variant=item.get("complementName") or None,
            )
        )
    return offers
