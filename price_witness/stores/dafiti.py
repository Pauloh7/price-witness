"""Dafiti, one offer per size. Witnesses: the price on display, the microdata and the size buttons.

The text "Produto Esgotado" (sold out) is in the HTML of every product, hidden, so it proves nothing.
The store publishes no barcode.
"""

from parsel import Selector

from price_witness.models import LayoutChanged, Offer
from price_witness.stores.base import agree, available, brl, number, only, text_of

SELLER = "product-seller-name-link"


def read(html: str) -> list[Offer]:
    page = Selector(html)
    name = text_of(only(page.css("h1"), "h1"))
    main = only(page.css("span[data-field=finalPrice][itemprop=price]"), "main price")
    price = brl(text_of(main))
    agree("price", price, number(main.attrib.get("content")))

    skus = [x.attrib.get("content", "") for x in page.css("meta[itemprop=sku]")]
    nodes = [n for n in page.xpath("//*[@itemtype='http://schema.org/Offer']") if n.css("meta[itemprop=price]")]
    if not skus or len(skus) != len(nodes) or len(set(skus)) != len(skus):
        raise LayoutChanged(f"{len(skus)} skus and {len(nodes)} offers")

    stock = {}
    for sku, node in zip(skus, nodes, strict=True):
        agree(f"{sku} currency", "BRL", only(node.css("meta[itemprop=priceCurrency]"), "currency").attrib["content"])
        agree(f"{sku} price", price, number(only(node.css("meta[itemprop=price]"), "price").attrib["content"]))
        stock[sku] = available(only(node.css("[itemprop=availability]"), "availability").attrib.get("content"))
    buttons = {b.attrib["data-value"]: text_of(b) for b in page.css("li[data-stock][data-value]")}
    agree("sizes on sale", sorted(buttons), sorted(sku for sku, yes in stock.items() if yes))

    sellers = {text_of(a) for a in page.xpath(f"//a[contains(@class, '{SELLER}')]")}
    seller = only(list(sellers), "seller") if buttons else None
    return [
        Offer(
            store="dafiti",
            sku=sku,
            name=name,
            in_stock=yes,
            price=price if yes else None,
            seller=seller if yes else None,
            variant=buttons.get(sku) or None,
        )
        for sku, yes in stock.items()
    ]
