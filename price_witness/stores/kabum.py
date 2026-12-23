"""KaBuM. Witnesses: the JSON-LD, the page's own state (__NEXT_DATA__) and the price on display.

The price is the one for cash payment (PIX), which is what the store advertises. It publishes no barcode.
"""

import json
import re
from decimal import ROUND_DOWN, Decimal

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, field, json_ld, number, only, reais, text_of

PLAN = re.compile(r"(\d+)x (R\$ [\d.]+,\d{2})")


def _card(page: Selector, price: Decimal) -> Decimal | None:
    """The price by card, confirmed by the instalments on display ("10x R$ 47,77", cents rounded down).

    None when the page offers a single payment: it then has a third price, lower than the one in the state.
    """
    plans = {m.groups() for m in (PLAN.fullmatch(text_of(x)) for x in page.css(".text-xs")) if m}
    count, amount = only(list(plans), "instalment plan")
    if int(count) == 1:
        return None
    agree("instalment", (price / int(count)).quantize(Decimal("0.01"), ROUND_DOWN), brl(amount))
    return price


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")
    offer = field(product, "offers", dict)
    in_stock, price = available(offer.get("availability")), reais(offer)
    try:
        data = json.loads(only(page.css("script#__NEXT_DATA__::text").getall(), "__NEXT_DATA__"))
        state = data["props"]["pageProps"]["product"]
    except (json.JSONDecodeError, KeyError, TypeError):
        raise LayoutChanged("__NEXT_DATA__ has no product") from None

    sku = field(product, "sku", str)
    agree("sku", sku, str(field(state, "id", int)))
    agree("stock", in_stock, field(state, "available", bool))
    agree("price", price, number(field(state, "prices", dict).get("priceWithDiscount")))
    shown = {brl(text_of(x)) for x in page.css("span.text-2xl") if "R$" in text_of(x)}
    card = None
    if in_stock:
        agree("price on display", {price}, shown)
        card = _card(page, number(state["prices"].get("price")))
    return [
        Offer(
            store="kabum",
            sku=sku,
            name=field(product, "name", str),
            in_stock=in_stock,
            price=price if in_stock else None,
            card_price=card,
            seller=field(state, "sellerName", str) if in_stock else None,
        )
    ]
