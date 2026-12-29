"""Ultrafarma, the same code as in `price_witness/stores/shops.py`, in a file of its own to be repaired."""

import re
from decimal import ROUND_HALF_UP, Decimal

from parsel import Selector

from price_witness.models import InStoreOnly, LayoutChanged
from price_witness.stores.base import agree, available, brl, field, json_ld, only, text_of
from price_witness.stores.jsonld import Item, Shop, stock, texts


def _class(name: str) -> str:
    return f"contains(concat(' ', normalize-space(@class), ' '), ' {name} ')"


# Ultrafarma: JSON-LD has the card price. The Pix price is only on display, next to the discount that explains it.

DETAILS = f"//*[{_class('product-details')}]"
DISCOUNT = re.compile(r"\((\d{1,2})% desconto\)")


def _ultrafarma(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    sku = field(product, "sku", str)
    agree("code on display", {sku}, texts(page, f"//*[{_class('product-references')}]//strong"))
    in_stock = stock(page, f"{DETAILS}//*[{_class('product-stock')}]", {"Em estoque": True, "Indisponível": False})
    offer = field(product, "offers", dict)
    if in_stock and page.xpath(f"{DETAILS}//*[{_class('exclusive-sale-in-physical-store')}]"):
        # "Em estoque" is then about that store: the data says OutOfStock, and there is nothing to buy with.
        agree("stock online", False, available(field(offer, "availability", str)))
        agree("buy buttons", 0, len(page.xpath(f"{DETAILS}//button")))
        raise InStoreOnly("marked as sold only in the physical store")
    return [Item(sku, field(product, "name", str), offer, in_stock)]


def _ultrafarma_pay(page: Selector, price: Decimal) -> tuple[Decimal, Decimal | None]:
    # A second amount here is the price of each unit when buying several, and the Pix price is then of that one.
    seen = page.xpath(f"{DETAILS}//*[{_class('product-price-parcel')}]/span")
    agree("price on display", price, brl(text_of(only(seen, "price for one unit"))))
    block = only(page.xpath(f"{DETAILS}//*[{_class('product-price-pix')}]"), "Pix price")
    match = DISCOUNT.fullmatch(text_of(only(block.xpath("./span"), "Pix discount")))
    if not match:
        raise LayoutChanged("the Pix discount is written in another way")
    pix = brl(text_of(only(block.xpath("./b"), "Pix amount")))
    expected = (price * (100 - int(match[1])) / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
    agree("Pix price", expected, pix)
    return pix, price


read = Shop("ultrafarma", _ultrafarma, _ultrafarma_pay).read
