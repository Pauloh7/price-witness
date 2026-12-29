"""Panvel, read the way most scrapers do: one place on the page for each fact."""

from decimal import Decimal
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged


def read(html: str) -> dict[str, Any]:
    page = Selector(html)
    name = page.css("h1::text").get()
    if not name:
        raise LayoutChanged("no name")
    if page.css(".unavailable-container__title"):
        return {"name": name.strip(), "in_stock": False, "price": None}
    price = page.css("span.deal-price::text").get()
    if not price:
        raise LayoutChanged("no price")
    amount = Decimal(price.replace("R$", "").replace(".", "").replace(",", ".").strip())
    return {"name": name.strip(), "in_stock": True, "price": amount}
