"""What a page can tell us, and the ways it can fail to."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class Verdict(StrEnum):
    OK = "ok"
    IN_STORE_ONLY = "in_store_only"
    LAYOUT_CHANGED = "layout_changed"
    BLOCKED = "blocked"
    CHALLENGE = "challenge"
    NOT_FOUND = "not_found"
    SITE_ERROR = "site_error"
    FETCH_ERROR = "fetch_error"


class LayoutChanged(Exception):
    """The page does not have the expected structure, or two parts of it disagree."""


class InStoreOnly(Exception):
    """The store marks the product as sold only in its physical stores: there is no online price to record."""


@dataclass(frozen=True)
class Offer:
    """One purchasable variant of a product, as one store shows it.

    `price` is what the buyer pays at once (Pix, in Brazil). `card_price` is the price by card, when the page states it.
    Many stores show both, so comparing one store's Pix price with another's card price would be wrong.
    """

    store: str
    sku: str
    name: str
    in_stock: bool
    price: Decimal | None
    seller: str | None = None
    gtin: str | None = None
    variant: str | None = None
    card_price: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.sku or not self.name:
            raise LayoutChanged("offer without sku or name")
        if self.in_stock and (self.price is None or self.price <= 0):
            raise LayoutChanged(f"{self.sku}: in stock with price {self.price}")
        if self.in_stock and not self.seller:
            raise LayoutChanged(f"{self.sku}: in stock without a seller")
        if not self.in_stock and self.price is not None:
            raise LayoutChanged(f"{self.sku}: a sold-out offer has no price")
        if self.card_price is not None and (self.price is None or self.card_price < self.price):
            raise LayoutChanged(f"{self.sku}: card price {self.card_price} with cash price {self.price}")
