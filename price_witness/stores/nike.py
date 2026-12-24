"""Nike.com.br. Witnesses: the JSON-LD and the prices on display (data-testid elements).

The JSON-LD price is the Pix/cash price. The card price is in ``old-price`` (original before Pix discount).
Not a marketplace: Nike is always the seller. No GTIN in the JSON-LD.
"""

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, field, json_ld, only, reais, text_of

SELLER = "Nike"


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")
    offer = field(product, "offers", dict)
    in_stock = available(offer.get("availability"))
    name = " ".join(field(product, "name", str).split())
    agree("name", name, text_of(only(page.css("h1"), "h1")))

    if in_stock:
        price = reais(offer)
        shown = brl(text_of(only(page.css("[data-testid=main-price]"), "main-price")))
        agree("price", price, shown)
        seller = SELLER
    else:
        if page.css("[data-testid=main-price]"):
            raise LayoutChanged("sold out, with a price on display")
        price = None
        seller = None

    return [
        Offer(
            store="nike",
            sku=field(product, "sku", str),
            name=name,
            in_stock=in_stock,
            price=price,
            seller=seller,
        )
    ]
