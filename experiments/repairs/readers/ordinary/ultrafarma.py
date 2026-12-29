"""Ultrafarma, read the way most scrapers do: one place on the page for each fact."""

from decimal import Decimal
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged


def read(html: str) -> dict[str, Any]:
    page = Selector(html)
    name = page.css(".product-title::text").get()
    if not name:
        raise LayoutChanged("no name")
    if "Indisponível" in page.css(".product-stock::text").get(""):
        return {"name": name.strip(), "in_stock": False, "price": None}
    price = page.css(".product-price-pix b::text").get()
    if not price:
        raise LayoutChanged("no price")
    amount = Decimal(price.replace("R$", "").replace(".", "").replace(",", ".").strip())
    return {"name": name.strip(), "in_stock": True, "price": amount}
