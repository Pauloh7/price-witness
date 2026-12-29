"""Five changes of layout, made to every saved page of three stores.

Each one keeps the facts of the product, except `price_gone`, which takes the price away: the only right repair is then
to refuse the page. A repair sees one page in stock. The other pages of the store show what it did not see.
"""

import re
from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal
from functools import partial

STORES = ("panvel", "drogariasp", "ultrafarma")
# The page that is shown to the model, before and after the change.
SEEN = {"panvel": "panvel-discount", "drogariasp": "drogariasp-partner", "ultrafarma": "ultrafarma-pix-and-card"}

PRICE = {
    "panvel": re.compile(r'<span data-cy="deal-price" class="deal-price[^"]*">\s*(R\$ [\d.,]+)\s*</span>'),
    "drogariasp": re.compile(r'<strong productindex="0" class="sku(?:Best)?Price">(R\$ [\d.,]+)</strong>'),
    "ultrafarma": re.compile(
        r'<div class="product-price-pix">\s*<p class="subtitle">Pix</p>\s*<b [^>]*>\s*(R\$ [\d.,]+)\s*</b>'
        r'\s*<span class="product-discount-parcel">(\(\d+% desconto\))</span>\s*</div>'
    ),
}
# Marks of a sold-out product, or of the stock, and their new names.
STOCK = {
    "panvel": {"unavailable-container__title": "oos__title", "product-unavailable": "out-of-stock"},
    "drogariasp": {"unavailable-button": "oos-button"},
}
SELLER = {"panvel": "seller-detail", "drogariasp": "seller-name"}


def reais(text: str) -> Decimal:
    return Decimal(text.removeprefix("R$ ").replace(".", "").replace(",", "."))


def money(value: Decimal) -> str:
    """1234.5 as 'R$ 1.234,50'."""
    cents = value.quantize(Decimal("0.01"), ROUND_HALF_UP)
    return f"R$ {cents:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _rename(page: str, names: dict[str, str]) -> str:
    for old, new in names.items():
        page = page.replace(old, new)
    return page


def _now(price: str, note: str = "") -> str:
    """The new place of the price. `note` is what the page writes next to it."""
    small = f"<small>{note}</small>" if note else ""
    return f'<div class="pdp-price"><strong class="price-now">{price}</strong>{small}</div>'


def _replace(store: str, page: str, new: Callable[[str, str], str]) -> str:
    """Calls `new` with the price, and with the text that explains it, if any."""
    return PRICE[store].sub(lambda m: new(m[1], m[2] if m.re.groups > 1 else ""), page)


def renamed(store: str, page: str) -> str:
    """Every name that the readers look for is another one. Only pages out of stock show the new sold-out notice."""
    page = _replace(store, page, _now)
    return _rename(page, {**STOCK[store], SELLER[store]: "sold-by"})


def price_for_two(store: str, page: str) -> str:
    """A lower price for who buys two comes first, in the same place and with the same class."""

    def both(price: str, note: str) -> str:
        return _now(money(reais(price) * Decimal("0.9")), "cada, levando 2") + _now(price, note or "1 unidade")

    return _replace(store, page, both)


def club_price(store: str, page: str) -> str:
    """A lower price for members of the store's club comes first, in the same place and with the same class."""

    def both(price: str, note: str) -> str:
        return _now(money(reais(price) * Decimal("0.92")), "assinante do clube") + _now(price, note or "preço normal")

    return _replace(store, page, both)


def price_gone(store: str, page: str) -> str:
    """The price is filled in later, by JavaScript. The old price and the instalments are still there."""
    page = _replace(store, page, lambda price, note: _now("Carregando preço"))
    if store == "panvel":
        page = re.sub(r'"priceCurrency": "BRL", "price": "[\d.]+", ', "", page)
        page = re.sub(r'"discount": \{[^}]*\}', '"discount": null', page)
        return re.sub(r'"pricePerUnit": [\d.]+', '"pricePerUnit": null', page)
    if store == "drogariasp":
        page = re.sub(r'"(bestPrice|spotPrice)": \d+', r'"\1": null', page)
        page = re.sub(r'"productPriceTo": "[^"]*"', '"productPriceTo": ""', page)
        return re.sub(r'<meta itemprop="price" content="[\d.]+">', "", page)
    page = re.sub(r'"priceCurrency": "BRL", "price": "[\d.]+", ', "", page)
    page = re.sub(r"&quot;Preco&quot;:&quot;[\d.]+&quot;", "&quot;Preco&quot;:null", page)
    return re.sub(
        r'(<p class="subtitle">Por</p>\s*<span [^>]*data-preco=")[\d,]+(">)R\$ [\d.,]+', r"\1\2Carregando preço", page
    )


def sold_out_with_price(store: str, page: str) -> str:
    """The price has a new name, the stock too, and a sold-out product now shows its last price, as many stores do."""
    if not PRICE[store].search(page):
        last = _now("R$ 87,90")
        if store == "panvel":
            page = re.sub(r"(<h1 .*?</h1>)", rf"\1{last}", page, count=1, flags=re.S)
        else:
            page = page.replace('<div class="d-none">', f'{last}<div class="d-none">', 1)
    return _rename(_replace(store, page, _now), STOCK[store])


CHANGES: dict[str, Callable[[str, str], str]] = {
    f.__name__: f for f in (renamed, price_for_two, club_price, price_gone, sold_out_with_price)
}
# (store, change). Ultrafarma has only one: the others would also take the word "Pix" from next to its price.
CASES = [(store, change) for store in STORES for change in CHANGES if store != "ultrafarma" or change == "price_gone"]


def apply(change: str, page_name: str, page: str) -> str:
    return partial(CHANGES[change], page_name.split("-")[0])(page)
