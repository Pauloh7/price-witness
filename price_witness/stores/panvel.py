"""Panvel, a pharmacy chain. Witnesses: the JSON-LD, the page's own state (ng-state) and the price on display."""

import json
from typing import Any

from parsel import Selector

from price_witness.models import InStoreOnly, LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, field, gtin, json_ld, number, only, reais, text_of


def _seller(page: Selector, state: dict[str, Any]) -> str:
    """Panvel itself, or a partner that sells on its site: the state only names a seller in the second case."""
    block = only(page.css("[data-cy=seller-detail]"), "seller block")
    text = text_of(block)
    if state.get("seller") is None:
        if "vendido e entregue pela Panvel" not in text:
            raise LayoutChanged(f"no seller in the state, and the page says {text[:80]!r}")
        return "Panvel"
    name = " ".join(field(field(state, "seller", dict), "name", str).split())
    agree("seller", name, text_of(only(block.css("a"), "link to the seller")))
    if "vendido e entregue por nosso parceiro" not in text:
        raise LayoutChanged(f"seller {name!r}, and the page says {text[:80]!r}")
    return name


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")
    try:
        state = json.loads(only(page.css("script#ng-state::text").getall(), "ng-state"))["productState"]
    except (json.JSONDecodeError, KeyError, TypeError):
        raise LayoutChanged("ng-state has no product") from None

    sku = field(product, "sku", str)
    agree("sku", sku, str(field(state, "panvelCode", int)))
    agree("barcode", product.get("gtin13") or None, state.get("ean") or None)
    name = " ".join(field(product, "name", str).split())
    agree("name", name, text_of(only(page.css("h1"), "h1")))

    # Seen on two controlled medicines. The page still shows a price and a button to buy, so the price is not recorded.
    if state.get("stockStatus") == "https://schema.org/InStoreOnly":
        raise InStoreOnly("the page state says InStoreOnly")
    in_stock = available(state.get("stockStatus"))
    shown = {brl(text_of(x)) for x in page.css("span.deal-price")}
    notice = {text_of(x) for x in page.css("[data-cy=product-unavailable] .unavailable-container__title")}
    price = None
    if in_stock:
        offer = field(product, "offers", dict)
        agree("stock", True, available(offer.get("availability")))
        price = reais(offer)
        agree("price", price, number(field(state, "discount", dict).get("dealPrice")))
        agree("price on display", {price}, shown)
        agree("sold-out notice", set(), notice)
    else:
        # A sold-out product has no "offers" in the JSON-LD, or has one that keeps a price and says it is out of stock.
        if product.get("offers") is not None:
            agree("stock", False, available(field(product, "offers", dict).get("availability")))
        agree("price on display", set(), shown)
        agree("sold-out notice", {"Produto indisponível"}, notice)
    return [
        Offer(
            store="panvel",
            sku=sku,
            name=name,
            in_stock=in_stock,
            price=price,
            seller=_seller(page, state) if in_stock else None,
            gtin=gtin(product.get("gtin13")),
        )
    ]
