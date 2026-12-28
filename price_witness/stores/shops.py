"""The stores read by `jsonld.py`: where each page shows its stock and its price.

Everything here was taken from pages saved in December 2026. A state that was not on any of them is refused.
"""

import json
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from parsel import Selector

from price_witness.models import InStoreOnly, LayoutChanged
from price_witness.stores.base import (
    agree,
    available,
    brl,
    field,
    json_ld,
    json_lds,
    number,
    only,
    page_props,
    reais,
    text_of,
)
from price_witness.stores.jsonld import Item, Shop, shown, stock, texts


def _class(name: str) -> str:
    return f"contains(concat(' ', normalize-space(@class), ' '), ' {name} ')"


# Hering: one price for all sizes, and each size with its own stock. The sizes are named in the page's state only.

HERING_PRICE = "//*[contains(@class, 'productDetailsPrice')]/p[@data-custom-atom-typography--variant='subtitle01']"
HERING_BUTTON = "//*[@id='add-to-cart-button-pdp']//button"


def _hering(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    group = only(field(product, "offers", list), "group of offers")
    offers = {field(o, "sku", str): o for o in field(group, "offers", list)}
    try:
        state = json.loads(only(page.css("script#__NEXT_DATA__::text").getall(), "__NEXT_DATA__"))
        custom = state["props"]["pageProps"]["data"]["product"]["customProduct"]
    except (json.JSONDecodeError, KeyError, TypeError):
        raise LayoutChanged("__NEXT_DATA__ has no sizes") from None
    sizes = field(custom, "items", list)
    boxes = page.xpath("//*[@id='sku-selector-custom']//*[@data-size-order]")
    marks = {box.attrib["data-size-order"]: box.attrib.get("data-custom-size-available") for box in boxes}
    if not len(boxes) == len(marks) == len(sizes) == len(offers) == len(group["offers"]):
        raise LayoutChanged("the sizes on display are not the ones in the data")
    items = []
    for size in sizes:
        sku, label = field(size, "itemId", str), field(size, "name", str)
        mark = marks.get(label.lower())
        if sku not in offers or mark not in ("true", "false"):
            raise LayoutChanged(f"size {label!r} is not on display")
        items.append(Item(sku, field(product, "name", str), offers[sku], mark == "true", size.get("ean"), label))
    button = stock(page, HERING_BUTTON, {"Adicionar à sacola": True, "Indisponível": False})
    agree("buy button", any(item.shown_in_stock for item in items), button)
    return items


# Lupo (Shopify): the size that is selected is never crossed out, so its stock is what the buy button says.


def _lupo(page: Selector) -> list[Item]:
    group = json_ld(page, "ProductGroup")
    variants = field(group, "hasVariant", list)
    picker = only(page.xpath("//variant-picker[not(ancestor::template)]"), "size picker")
    boxes, labels = picker.xpath(".//input"), [text_of(x) for x in picker.xpath(".//label")]
    if not len(variants) == len(boxes) == len(labels):
        raise LayoutChanged("the sizes on display are not the ones in the data")
    chosen = only([i for i, box in enumerate(boxes) if "checked" in box.attrib], "selected size")
    buttons = "//buy-buttons[not(ancestor::template)]//button"
    button = stock(page, buttons, {"Adicionar à sacola": True, "Esgotado": False})
    items = []
    for i, (variant, box, label) in enumerate(zip(variants, boxes, labels, strict=True)):
        # "Boxer Micromodal - Preto - 9990 / P (38 a 40)", under a box that says "P".
        name = field(variant, "name", str)
        size = name.rpartition(" / ")[2]
        if not label or size.split(" (")[0] != label:
            raise LayoutChanged(f"size {size!r} is on display as {label!r}")
        crossed_out = "disabled" in box.attrib
        if i == chosen and crossed_out:
            raise LayoutChanged(f"size {size!r} is selected and crossed out")
        in_stock = button if i == chosen else not crossed_out
        items.append(
            Item(
                field(variant, "sku", str),
                field(group, "name", str),
                field(variant, "offers", dict),
                in_stock,
                variant.get("gtin"),
                size,
            )
        )
    return items


def _lupo_pay(page: Selector, price: Decimal) -> tuple[Decimal, Decimal | None]:
    seen = texts(page, f"//sale-price[not(ancestor::template)][{_class('text-lg')}]")
    agree("price on display", {price}, {brl(text.removeprefix("Preço promocional")) for text in seen})
    return price, None


# Brastemp and Consul: the same company and the same page. A second JSON-LD product carries only the reviews.

WHIRLPOOL_BUTTON = "//*[@data-fs-buy-button]"


def _whirlpool(page: Selector) -> list[Item]:
    product = only([p for p in json_lds(page, "Product") if "offers" in p], "product with an offer")
    sku = field(product, "sku", str)
    states = set(page.xpath("//@data-fs-product-settings-state").getall())
    state = only(sorted(states), "stock state")
    if state not in ("in-stock", "out-of-stock"):
        raise LayoutChanged(f"unknown stock state: {state!r}")
    notice = bool(page.xpath(f"//h2[{_class('data-fs-out-of-stock-title')}]"))
    agree("sold-out notice", state == "out-of-stock", notice)
    offer = field(product, "offers", dict)
    seller = None
    if state == "in-stock":
        agree("code on the buy button", {sku}, set(page.xpath(f"{WHIRLPOOL_BUTTON}/@data-sku").getall()))
        code = only(sorted(set(page.xpath(f"{WHIRLPOOL_BUTTON}/@data-seller").getall())), "seller on the buy button")
        # In VTEX, seller 1 is the store itself.
        if code != "1":
            seller = _whirlpool_partner(page, code, reais(offer))
    return [Item(sku, field(product, "name", str), offer, state == "in-stock", product.get("gtin"), seller=seller)]


def _whirlpool_partner(page: Selector, code: str, price: Decimal) -> str:
    """Another seller inside the site, known only by its code. The page's state must have it as the one with stock."""
    product = field(field(page_props(page), "data", dict), "product", dict)
    offers = field(field(product, "offers", dict), "offers", list)
    deal = only([x for x in offers if available(field(x, "availability", str))], "seller with stock")
    agree("seller on the buy button", code, field(field(deal, "seller", dict), "identifier", str))
    agree("price of the seller", price, reais(deal))
    return code


WHIRLPOOL_PRICE = shown("//*[@data-fs-product-price]//*[@data-fs-price-variant='spot']")


# Telhanorte: two JSON-LD products when it is on sale, one or none when it is not. The Pix price is the lower of two.

VTEX_APP = "telhanorte-telha-store-app-1-x"
TELHANORTE_BUTTON = "//*[contains(@class, 'add-to-cart-button-0-x-buttonText')]"
BY_CARD = re.compile(r"(R\$ [\d.]+,\d{2}) (?:em até \d+x de R\$ [\d.]+,\d{2} )?sem juros no cartão")


def _telhanorte_group(page: Selector) -> dict[str, Any]:
    kind = "AggregateOffer"
    found = [p for p in json_lds(page, "Product") if field(p, "offers", dict).get("@type") == kind]
    product: dict[str, Any] = only(found, "product with a group of offers")
    return product


def _telhanorte_state(page: Selector) -> tuple[dict[str, Any], int]:
    """The product in the page's own state, and how many are left."""
    try:
        state = json.loads(only(page.xpath("//script[contains(., '\"AvailableQuantity\"')]/text()").getall(), "state"))
    except json.JSONDecodeError:
        raise LayoutChanged("the page's state is not valid JSON") from None
    parts = [part for part in state.values() if isinstance(part, dict)] if isinstance(state, dict) else []
    offer = only([part for part in parts if "AvailableQuantity" in part], "quantity")
    product = only([part for part in parts if "itemId" in part], "product in the state")
    return product, field(offer, "AvailableQuantity", int)


def _telhanorte_box(page: Selector, amount: Decimal) -> Decimal:
    """Tiles are sold by the box, and part of the data has the price per square metre: 38.90 x 1.95 m² = 75.86."""
    units = _telhanorte_state(page)[0].get("unitMultiplier")
    if isinstance(units, bool) or not isinstance(units, int | float) or units <= 0:
        raise LayoutChanged(f"units in a box: {units!r}")
    return (amount * Decimal(str(units))).quantize(Decimal("0.01"), ROUND_HALF_UP)


def _telhanorte(page: Selector) -> list[Item]:
    in_stock = stock(page, TELHANORTE_BUTTON, {"Adicionar ao carrinho": True, "Indisponível": False})
    if not in_stock and not json_lds(page, "Product"):
        # Silence is no proof: the state must say that there are none left.
        product, left = _telhanorte_state(page)
        agree("quantity left", 0, left)
        gone = {"availability": "https://schema.org/OutOfStock"}
        sku = field(product, "itemId", str)
        return [Item(sku, field(product, "nameComplete", str), gone, False, product.get("ean"))]
    product = _telhanorte_group(page)
    offer = only(field(product["offers"], "offers", list), "seller")
    sku, name = field(product, "sku", str).lstrip("0"), field(product, "name", str)
    if not in_stock:
        return [Item(sku, name, offer, False)]
    other = only([p for p in json_lds(page, "Product") if p != product], "second product")
    agree("code", sku, field(other, "sku", str))
    whole = field(other, "offers", dict)
    agree(
        "stock in the data", available(field(offer, "availability", str)), available(field(whole, "availability", str))
    )
    agree("price in the data", _telhanorte_box(page, reais(offer)), reais(whole))
    return [Item(sku, name, whole, True, other.get("gtin13"))]


def _telhanorte_pay(page: Selector, price: Decimal) -> tuple[Decimal, Decimal | None]:
    seen = texts(page, f"//*[{_class(f'{VTEX_APP}-preco-best-un')}]")
    agree("price on display", {price}, {brl(text.removesuffix(" no pix")) for text in seen})
    stated = [BY_CARD.fullmatch(text) for text in texts(page, f"//*[{_class(f'{VTEX_APP}-texto-preco-cartao')}]")]
    match = only(stated, "card price")
    if not match:
        raise LayoutChanged("the card price is written in another way")
    card = brl(match[1])
    agree("card price", _telhanorte_box(page, number(_telhanorte_group(page)["offers"].get("highPrice"))), card)
    return price, card


# Boticário: the buy button carries the code and the price of the option on display. Other options have other pages.


def _boticario(page: Selector) -> list[Item]:
    code = only(sorted(texts(page, "//strong[normalize-space(.)='Cod:']/..")), "product code")
    sku = code.removeprefix("Cod: ")
    notice = texts(page, f"//*[{_class('unavailable')} or {_class('notify-me-heading-title')}]")
    if notice:
        agree("sold-out notice", {"Produto indisponível"}, notice)
        agree("buy buttons of a sold-out product", 0, len(page.xpath("//a[@data-cy='buy-button']")))
    else:
        agree("code on the buy button", sku, field(_boticario_bought(page), "sku", str))
    listed = [*json_lds(page, "Product"), *json_lds(page, "ProductGroup")]
    root = only(listed, "JSON-LD product")
    options = field(root, "hasVariant", list) if "hasVariant" in root else [root]
    product = only([p for p in options if field(p, "sku", str) == sku], "option on display")
    return [Item(sku, field(product, "name", str), field(product, "offers", dict), not notice, product.get("gtin"))]


def _boticario_bought(page: Selector) -> dict[str, Any]:
    button = only(page.xpath("//a[@data-cy='buy-button']"), "buy button")
    agree("buy button", "Comprar", text_of(button))
    try:
        cart = json.loads(button.attrib.get("data-sku", ""))
    except json.JSONDecodeError:
        raise LayoutChanged("the buy button has no product") from None
    bought: dict[str, Any] = only(cart if isinstance(cart, list) else [], "product on the buy button")
    agree("quantity", 1, bought.get("quantity"))
    # Sold by the store itself. No other value was seen.
    agree("kind of seller", "ecomm-1p", bought.get("type"))
    return bought


def _boticario_pay(page: Selector, price: Decimal) -> tuple[Decimal, Decimal | None]:
    agree("price on the buy button", price, number(_boticario_bought(page).get("price")))
    amounts = page.xpath(
        f"//*[{_class('buybox-v2__price-value-amount')}]/ancestor::*[{_class('nproduct-price-value')}]"
    )
    agree("price on display", {price}, {brl(text_of(x)) for x in amounts})
    return price, None


# Natura: the suggestions repeat the price's id and the buttons, so only the first ones after the product's code count.

NATURA_CODE = "//p[starts-with(normalize-space(.), 'cod. ')]"
NATURA_BUTTON = (
    f"({NATURA_CODE}/following::button[normalize-space(@aria-label)='adicionar à sacola' or"
    " normalize-space(.)='me avise'])[1]"
)


def _natura(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    sku = field(product, "sku", str)
    agree("code on display", f"cod. {sku}", only(sorted(texts(page, NATURA_CODE)), "product code"))
    button = only(page.xpath(NATURA_BUTTON), "buy button")
    words = {"adicionar à sacola": True, "me avise": False}
    in_stock = words.get(text_of(button))
    if in_stock is None or "disabled" in button.attrib:
        raise LayoutChanged("the buy button is off, or says something else")
    return [Item(sku, field(product, "name", str), field(product, "offers", dict), in_stock)]


# With a discount, the id is on a block that also has the old price.
NATURA_PRICE = f"({NATURA_CODE}/following::*[@id='product-price'])[1]/descendant-or-self::span[{_class('text-xl')}]"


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


# Americanas: a marketplace. The data does not name the seller, and the page does, in a link when it is a partner.


def _americanas(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    notice = texts(page, "//*[contains(@class, 'ProductUnavailable_unavailableText__')]")
    prices = page.xpath(AMERICANAS_PRICE)
    if notice:
        agree("sold-out notice", {"poxa, produto sem estoque :("}, notice)
        agree("prices of a sold-out product", 0, len(prices))
    sold_by = page.xpath("//*[contains(@class, 'SoldBy_soldBy__')]")
    seller = None
    if not notice:
        names = {text_of(x) for x in sold_by.xpath("./span | ./a[not(normalize-space(.)='saiba mais')]")}
        seller = only(sorted(names), "seller")
        if not re.match(
            rf"Este produto é vendido (e entregue )?por {re.escape(seller)}", text_of(only(sold_by, "seller"))
        ):
            raise LayoutChanged("the seller is written in another way")
        # The amount is the Pix price when it is labelled so, and then the seller has a discount for that payment.
        label = texts(page, "//*[contains(@class, 'ProductPrice_paymentFormat__')]")
        if label not in (set(), {"no Pix"}):
            raise LayoutChanged(f"unknown price label: {label}")
        agree("Pix discount", _americanas_pix(page), bool(label))
    offer = field(product, "offers", dict)
    sku, name = field(product, "sku", str), field(product, "name", str)
    return [Item(sku, name, offer, not notice, product.get("gtin"), seller=seller)]


def _americanas_pix(page: Selector) -> bool:
    sellers = field(field(field(page_props(page), "data", dict), "product", dict), "sellers", list)
    deals = [field(seller, "commertialOffer", dict) for seller in sellers]
    deal = only([x for x in deals if field(x, "AvailableQuantity", int) > 0], "seller with stock")
    rules = [
        rule
        for teaser in field(deal, "teasers", list)
        for rule in field(field(teaser, "conditions", dict), "parameters", list)
    ]
    return any(
        field(rule, "name", str) == "PaymentMethodId" and field(rule, "value", str) == AMERICANAS_PIX for rule in rules
    )


AMERICANAS_PIX = "125"
AMERICANAS_PRICE = "//*[contains(@class, 'ProductPrice_productPrice__')]"


# Tok&Stok: the data has the Pix price, and the page shows both. A sold-out page has the notice and no price.

TOKSTOK_PRICES = "//*[@data-testid='prices']"


def _tokstok(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    sku = field(product, "sku", str)
    state = field(page_props(page), "product", dict)
    agree("code", sku, field(state, "id", str))
    word = field(state, "stockAvailability", str)
    if word not in ("available", "sold-out"):
        raise LayoutChanged(f"unknown stock state: {word!r}")
    agree("quantity left", word == "available", field(state, "availableQuantity", int) > 0)
    agree("prices on display", word == "available", bool(page.xpath(TOKSTOK_PRICES)))
    return [Item(sku, field(product, "name", str), field(product, "offers", dict), word == "available")]


def _tokstok_pay(page: Selector, price: Decimal) -> tuple[Decimal, Decimal | None]:
    card = only(sorted(texts(page, f"{TOKSTOK_PRICES}/p[starts-with(@aria-label, 'preço atual')]")), "card price")
    lines = texts(page, f"{TOKSTOK_PRICES}//p[contains(., 'no Pix')]")
    agree("Pix price", {price}, {brl(line.removesuffix(" à vista no Pix")) for line in lines})
    simulated = field(field(page_props(page), "product", dict), "simulationPrice", dict)
    agree("card price", number(simulated.get("price")), brl(card))
    return price, brl(card)


# Ri Happy: the data has the card price and always names Ri Happy. The Pix price and the real seller are on display.

RIHAPPY_BUTTON = "//*[@data-testid='buy-button']"
RIHAPPY_PIX = re.compile(r"(R\$ [\d.]+,\d{2}) no PIX · (\d{1,2})% de DESCONTO")


def _rihappy(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    sku = field(product, "sku", str)
    notice = page.xpath("//p[starts-with(normalize-space(.), 'Poxa! O produto não está mais disponível')]")
    seller = None
    if notice:
        agree("buy buttons of a sold-out product", 0, len(page.xpath(RIHAPPY_BUTTON)))
    else:
        agree("code on the buy button", {sku}, set(page.xpath(f"{RIHAPPY_BUTTON}/@data-sku").getall()))
        line = "//p[starts-with(normalize-space(.), 'Vendido e entregue por ')]"
        seller = only(sorted(texts(page, f"{line}/strong")), "seller")
        agree("line with the seller", {f"Vendido e entregue por {seller}"}, texts(page, line))
        own = page.xpath(f"{RIHAPPY_BUTTON}/@data-seller").getall()
        agree("sold by the store itself", set(own) == {"1"}, seller == "Ri Happy")
    offer = field(product, "offers", dict)
    return [Item(sku, field(product, "name", str), offer, not notice, product.get("gtin13"), seller=seller)]


def _rihappy_pay(page: Selector, price: Decimal) -> tuple[Decimal, Decimal | None]:
    agree("price on display", {price}, {brl(text) for text in texts(page, f"//span[{_class('text-2xl')}]")})
    lines = texts(page, "//p[contains(., 'PIX')]")
    if not lines:
        # Partners give no Pix discount. On what the store itself sells, the line was always there.
        agree("sold by a partner", False, "1" in page.xpath(f"{RIHAPPY_BUTTON}/@data-seller").getall())
        return price, None
    match = RIHAPPY_PIX.fullmatch(only(sorted(lines), "Pix price"))
    if not match:
        raise LayoutChanged("the Pix price is written in another way")
    return brl(match[1]), price


# Zona Sul: no sold-out page was seen, so a page without the buy button is refused.


def _zonasul(page: Selector) -> list[Item]:
    product = json_ld(page, "Product")
    name = " ".join(field(product, "name", str).split())
    code = only(sorted(texts(page, "//main//p[starts-with(normalize-space(.), 'Código do Produto: ')]")), "code")
    sku = code.removeprefix("Código do Produto: ")
    # The data repeats the barcode as the sku. Without a barcode, it has the code on display.
    agree("code in the data", product.get("gtin", sku), field(product, "sku", str))
    label = only(page.xpath("//main//button[contains(@aria-label, 'ao carrinho')]/@aria-label").getall(), "buy button")
    agree("buy button", f"Adicionar {name} ao carrinho", " ".join(label.split()))
    return [Item(sku, name, field(product, "offers", dict), True, product.get("gtin"))]


ZONASUL_PRICE = f"//main//span[{_class('text-primary')} and {_class('text-2xl')}]"


HERING = Shop("hering", _hering, shown(HERING_PRICE))
LUPO = Shop("lupo", _lupo, _lupo_pay, "Lupo")
BRASTEMP = Shop("brastemp", _whirlpool, WHIRLPOOL_PRICE, "Brastemp")
CONSUL = Shop("consul", _whirlpool, WHIRLPOOL_PRICE, "Consul")
TELHANORTE = Shop("telhanorte", _telhanorte, _telhanorte_pay)
BOTICARIO = Shop("boticario", _boticario, _boticario_pay, "O Boticário")
NATURA = Shop("natura", _natura, shown(NATURA_PRICE), "Natura")
ULTRAFARMA = Shop("ultrafarma", _ultrafarma, _ultrafarma_pay)
AMERICANAS = Shop("americanas", _americanas, shown(AMERICANAS_PRICE))
TOKSTOK = Shop("tokstok", _tokstok, _tokstok_pay, "Tok&Stok")
RIHAPPY = Shop("rihappy", _rihappy, _rihappy_pay)
ZONASUL = Shop("zonasul", _zonasul, shown(ZONASUL_PRICE), "Zona Sul")
