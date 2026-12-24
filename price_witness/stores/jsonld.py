"""One reader for the stores that describe the product in JSON-LD, each of them set up in `shops.py`.

JSON-LD is one witness and never enough alone: the other is what the page shows the buyer. A shop says where its page
shows the stock (`items`) and the price (`pay`). The rules that turn both into an offer are here, the same for all.
"""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from html import unescape
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, field, gtin, only, reais, text_of


@dataclass(frozen=True)
class Item:
    """A product, or one size of it: its JSON-LD offer, and the stock that the page shows."""

    sku: str
    name: str
    offer: dict[str, Any]
    shown_in_stock: bool
    gtin: Any = None
    variant: str | None = None
    # For a page that shows each item's price, or seller, in the same place as its stock.
    price: Decimal | None = None
    card_price: Decimal | None = None
    seller: str | None = None


@dataclass(frozen=True)
class Shop:
    store: str
    items: Callable[[Selector], list[Item]]
    # The JSON-LD price, checked against the page: what is paid at once, and by card when the page states it.
    # None when each item already brings its own.
    pay: Callable[[Selector, Decimal], tuple[Decimal, Decimal | None]] | None = None
    # Who sells, for a store whose JSON-LD names nobody.
    seller: str | None = None

    def read(self, html: str) -> list[Offer]:
        page = Selector(html or "<html></html>")
        items = self.items(page)
        if not items or len({item.sku for item in items}) != len(items):
            raise LayoutChanged("no product, or a repeated sku")
        return [self._offer(page, item) for item in items]

    def _offer(self, page: Selector, item: Item) -> Offer:
        in_stock = available(field(item.offer, "availability", str))
        agree(f"{item.sku} stock", in_stock, item.shown_in_stock)
        cash = card = None
        if in_stock:
            cash, card = reais(item.offer), item.card_price
            if self.pay:
                cash, card = self.pay(page, cash)
            else:
                agree(f"{item.sku} price", cash, item.price)
        return Offer(
            store=self.store,
            sku=item.sku,
            name=" ".join(unescape(item.name).split()),
            in_stock=in_stock,
            price=cash,
            card_price=card,
            seller=(item.seller or self._seller(item.offer)) if in_stock else None,
            gtin=gtin(item.gtin),
            variant=item.variant,
        )

    def _seller(self, offer: dict[str, Any]) -> str | None:
        if "seller" not in offer and self.seller:
            return self.seller
        name: str = field(field(offer, "seller", dict), "name", str)
        return name.strip()


def texts(page: Selector, xpath: str) -> set[str]:
    """The distinct texts found: a page often repeats a block for phone and desktop, and the copies must agree."""
    return {text_of(node) for node in page.xpath(xpath)}


def stock(page: Selector, xpath: str, words: dict[str, bool]) -> bool:
    """The stock in the store's own words. A word that is not on the list is not guessed."""
    word = only(sorted(texts(page, xpath)), "stock notice")
    if word not in words:
        raise LayoutChanged(f"unknown stock notice: {word[:60]!r}")
    return words[word]


def shown(xpath: str) -> Callable[[Selector, Decimal], tuple[Decimal, Decimal | None]]:
    """A store with a single price, on display at this place."""

    def pay(page: Selector, price: Decimal) -> tuple[Decimal, Decimal | None]:
        agree("price on display", {price}, {brl(text) for text in texts(page, xpath)})
        return price, None

    return pay
