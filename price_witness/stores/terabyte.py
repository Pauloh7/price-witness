"""Terabyte. Witnesses: the JSON-LD and the prices on display (#valVista for Pix, #valParc for card).

Not a marketplace: Terabyte is always the seller. The JSON-LD name may differ from the h1, so the h1 is the name.
"""

from decimal import Decimal

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, field, gtin, json_ld, number, only, text_of

SELLER = "Terabyte"
SOLD_OUT = "Produto Indisponível"


def read(html: str) -> list[Offer]:
    page = Selector(html)
    product = json_ld(page, "Product")
    offer = field(product, "offers", dict)
    in_stock = available(offer.get("availability"))
    name = text_of(only(page.css("h1"), "h1"))

    if in_stock:
        price = number(offer.get("price"))
        if field(offer, "priceCurrency", str) != "BRL":
            raise LayoutChanged(f"unexpected currency {offer['priceCurrency']!r}")
        shown = brl(text_of(only(page.css("#valVista"), "#valVista")))
        agree("price", price, shown)
        card_shown = brl(text_of(only(page.css("#valParc"), "#valParc")))
        spec = offer.get("priceSpecification")
        if isinstance(spec, dict):
            card_ld = number(spec.get("price"))
            agree("card price", card_ld, card_shown)
        card_price = card_shown if card_shown > price else None
    else:
        price = None
        card_price = None
        notices = page.css(".indisponivel")
        if not notices or SOLD_OUT not in text_of(notices[0]):
            raise LayoutChanged("out of stock without the sold-out notice")
        vista = brl(text_of(only(page.css("#valVista"), "#valVista")))
        agree("price of a sold-out product", Decimal(0), vista)

    return [
        Offer(
            store="terabyte",
            sku=field(product, "sku", str),
            name=name,
            in_stock=in_stock,
            price=price,
            card_price=card_price,
            seller=SELLER if in_stock else None,
            gtin=gtin(product.get("gtin13")),
        )
    ]
