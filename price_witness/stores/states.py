"""The stores read by `jsonld.py` whose pages show no price before JavaScript runs.

The second witness is the state that the page is drawn from. Everything here was taken from pages saved in December
2026. A state that was not on any of them is refused.
"""

import json
from decimal import Decimal
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged
from price_witness.stores.base import agree, brl, field, json_ld, number, only, page_props
from price_witness.stores.jsonld import Item, Shop, texts

# Motorola and Océane (VTEX): spotPrice is the Pix price and Price is the one in instalments.


def _follow(state: dict[str, Any], owner: dict[str, Any], key: str) -> list[dict[str, Any]]:
    """The objects that this one points to: a kit's parts are in the state too, but the product does not list them."""
    return [field(state, field(link, "id", str), dict) for link in field(owner, key, list)]


def _vtex(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    listed = field(field(product, "offers", dict), "offers", list)
    # The JSON-LD writes the code 1896 as 00001896.
    offers = {field(offer, "sku", str).lstrip("0"): offer for offer in listed}
    try:
        state = json.loads(only(page.xpath("//template[@data-varname='__STATE__']/script/text()").getall(), "state"))
    except json.JSONDecodeError:
        raise LayoutChanged("the page's state is not valid JSON") from None
    parts = state.values() if isinstance(state, dict) else []
    main = only([x for x in parts if isinstance(x, dict) and x.get("__typename") == "Product"], "product in the state")
    skus = {field(sku, "itemId", str): sku for sku in _follow(state, main, "items")}
    if not len(listed) == len(offers) == len(skus) == len(main["items"]):
        raise LayoutChanged("the options in the state are not the ones in the data")
    items = []
    for code, sku in skus.items():
        seller = only(_follow(state, sku, "sellers"), "seller")
        deal = field(state, field(field(seller, "commertialOffer", dict), "id", str), dict)
        in_stock = field(deal, "AvailableQuantity", int) > 0
        cash = card = None
        if in_stock:
            cash, card = number(deal.get("spotPrice")), number(deal.get("Price"))
            ways = _follow(state, deal, "Installments")
            pix = only([way for way in ways if way.get("PaymentSystemName") == "Pix"], "way to pay by Pix")
            agree("Pix price", cash, number(pix.get("Value")))
            if card not in {number(way.get("TotalValuePlusInterestRate")) for way in ways}:
                raise LayoutChanged(f"no way to pay adds up to the card price {card}")
        offer = field(offers, code, dict)
        name = field(seller, "sellerName", str)
        agree("seller", name, field(field(offer, "seller", dict), "name", str))
        option = field(sku, "name", str) if len(skus) > 1 else None
        title = field(product, "name", str)
        items.append(Item(code, title, offer, in_stock, sku.get("ean"), option, cash, card, name))
    return items


# Polishop: the price in the data is the Pix one. The cart that the page simulates has the card price, in cents.


def _cents(value: Any) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, int):
        raise LayoutChanged(f"not an amount in cents: {value!r}")
    return (Decimal(value) / 100).quantize(Decimal("0.01"))


def _polishop(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    sku = field(product, "sku", str)
    state = field(field(page_props(page), "data", dict), "product", dict)
    agree("code", sku, field(state, "sku", str))
    deal = only(field(field(state, "offers", dict), "offers", list), "seller")
    # In VTEX, seller 1 is the store itself: the JSON-LD leaves the name empty.
    agree("seller", "1", field(field(deal, "seller", dict), "identifier", str))
    in_stock = field(deal, "quantity", int) > 0
    cash = card = None
    if in_stock:
        cart = field(state, "cartSimulation", dict)
        line = only(field(cart, "items", list), "product in the cart")
        # The cart may still have what the page calls sold out, so it is only asked about what is on sale.
        agree("stock in the cart", "available", field(line, "availability", str))
        cash, card = number(deal.get("price")), _cents(line.get("price"))
        ways = field(field(cart, "paymentData", dict), "installmentOptions", list)
        once = [way for group in ways for way in field(group, "installments", list) if field(way, "count", int) == 1]
        if card not in {_cents(way.get("value")) for way in once}:
            raise LayoutChanged(f"no way to pay adds up to the card price {card}")
    offer = field(product, "offers", dict)
    offer = only(field(offer, "offers", list), "offer") if "offers" in offer else offer
    return [Item(sku, field(product, "name", str), offer, in_stock, product.get("gtin"), None, cash, card, "Polishop")]


# Arezzo: one offer per size. Another object in the same JSON-LD list sums up the other colours.


def _arezzo(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    offers = {field(o, "sku", str): o for o in field(product, "offers", list) if field(o, "@type", str) == "Offer"}
    state = field(page_props(page), "product", dict)
    sizes = field(state, "variantOptions", list)
    if not len(offers) == len(sizes) == len({field(size, "code", str) for size in sizes}):
        raise LayoutChanged("the sizes in the state are not the ones in the data")
    # No product had a price of its own for Pix. One that has it would need another reading.
    agree("Pix discount", 0, number(field(state, "priceFormattedDiscountPix", dict).get("value")))
    items = []
    for size in sizes:
        code = size["code"]
        reduced = number(field(size, "discountPrice", dict).get("value"))
        price = reduced or number(field(size, "priceData", dict).get("value"))
        in_stock = field(field(size, "stock", dict), "stockLevel", int) > 0
        label = field(size, "displayText", str)
        items.append(Item(code, field(product, "name", str), field(offers, code, dict), in_stock, None, label, price))
    return items


# Renner: only the size that the page opens with is described. No sold-out page was seen, so that state is refused.


def _renner(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    state = field(page_props(page), "product", dict)
    sku = field(product, "sku", str)
    agree("code", sku, field(state, "skuId", str))
    agree("sold out", False, field(state, "outOfStock", bool))
    agree("can be bought", True, field(state, "purchasable", bool))
    button = "//button[contains(@class, 'ProductInformation_actionBuy__')]"
    agree("buy button", {"Adicionar à sacola"}, texts(page, button))
    # As written for the buyer: the raw numbers may have a third decimal. Without a discount, the first is R$ 0,00.
    price = brl(field(state, "salePriceFormatted", str)) or brl(field(state, "listPriceFormatted", str))
    sold_by = "//*[contains(@class, 'SoldAndDeliveredBy_container__')]"
    seller = only(
        sorted(texts(page, f"{sold_by}/*[contains(@class, 'SoldAndDeliveredBy_storeName__')]//span")), "seller"
    )
    offer = field(product, "offers", dict)
    size = field(state, "variants", str)
    return [Item(sku, field(product, "name", str), offer, True, product.get("gtin13"), size, price, None, seller)]


MOTOROLA = Shop("motorola", _vtex)
OCEANE = Shop("oceane", _vtex)
POLISHOP = Shop("polishop", _polishop)
AREZZO = Shop("arezzo", _arezzo, seller="Arezzo")
RENNER = Shop("renner", _renner)
