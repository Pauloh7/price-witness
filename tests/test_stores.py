import re
from decimal import Decimal

import pytest

from price_witness.cli import main
from price_witness.models import LayoutChanged, Offer
from price_witness.stores import STORES
from price_witness.stores.base import available, brl, gtin, number
from tests.conftest import PAGES, store_of

# Typed by hand from the pages, not copied from the readers' output.
# page: (offers, in stock, cash price, card price, seller, barcode) of the first offer
EXPECTED = {
    "panvel-discount": (1, 1, "113.59", None, "Panvel", "07896083400607"),
    "panvel-pack-price": (1, 1, "16.99", None, "Panvel", "07893189118184"),
    "panvel-partner": (1, 1, "119.00", None, "Época Cosméticos", "00079625019940"),
    "epoca-marketplace": (1, 1, "69.90", "69.90", "Evas Perfumaria", "07898606745967"),
    "epoca-size-sold-out": (2, 1, "236.54", "248.99", "Época Cosméticos", "08411061081006"),
    "epoca-three-sizes": (3, 3, "507.59", "534.31", "Época Cosméticos", "03423222108250"),
    "kabum-pix-and-card": (1, 1, "429.99", "477.77", "KaBuM!", None),
    "drogariasp-own": (1, 1, "62.41", None, "Drogaria São Paulo", "07896658039386"),
    "drogariasp-partner": (1, 1, "253.00", None, "KASSIO PERFUMARIA", "06085010094977"),
    "drogariasp-upc": (1, 1, "107.00", None, "KASSIO PERFUMARIA", "00309970126490"),
    "decathlon-upc": (1, 1, "135.99", "135.99", None, "00194979033661"),
    "hering-size-sold-out": (3, 2, "29.99", None, "CIA. HERING", "07909904733843"),
    "lupo-size-sold-out": (4, 2, "47.90", None, "Lupo", "07909392783627"),
    "brastemp-in-stock": (1, 1, "519.90", None, "Brastemp", "07891129464728"),
    "consul-in-stock": (1, 1, "145.90", None, "Consul", "07891129329041"),
    "telhanorte-pix-and-card": (1, 1, "1128.50", "1187.90", "Telhanorte", "07898408093464"),
    "telhanorte-one-price": (1, 1, "18.90", "18.90", "Telhanorte", "07896380131068"),
    "telhanorte-tile-box": (1, 1, "75.86", "75.86", "Telhanorte", "07908064305655"),
    "boticario-in-stock": (1, 1, "57.90", None, "O Boticário", "07891033889112"),
    "boticario-other-option-gone": (1, 1, "199.90", None, "O Boticário", None),
    "boticario-no-seller-in-data": (1, 1, "199.90", None, "O Boticário", None),
    "natura-discount": (1, 1, "263.84", None, "Natura", None),
    "natura-no-discount": (1, 1, "56.90", None, "Natura", None),
    "ultrafarma-pix-and-card": (1, 1, "89.52", "92.29", "Ultrafarma", None),
    "motorola-pix-and-card": (1, 1, "159.00", "167.37", "Motorola", "06955226411458"),
    "oceane-kit": (1, 1, "145.90", "145.90", "PROMEX COMERCIO, IMPORTACAO E EXPORTACAO LTDA", "07908725508029"),
    "polishop-pix-and-card": (1, 1, "169.96", "199.95", "Polishop", "07909484044803"),
    "arezzo-size-sold-out": (8, 3, "249.90", None, "Arezzo", None),
    "arezzo-float-price": (1, 1, "189.90", None, "Arezzo", None),
    "renner-partner": (1, 1, "464.90", None, "FutFanatics", None),
    "renner-own": (1, 1, "139.90", None, "Lojas Renner", None),
    "americanas-own": (1, 1, "10.99", None, "americanas", "07892840800000"),
    "americanas-partner": (1, 1, "1149.98", None, "Madeira Madeira", "07909903472293"),
    "tokstok-pix-and-card": (1, 1, "224.91", "249.90", "Tok&Stok", None),
    "rihappy-own-discount": (1, 1, "51.29", "53.99", "Ri Happy", "07896448111438"),
    "rihappy-partner": (1, 1, "64.99", None, "BUMERANG BRINQUEDOS", "07896647009833"),
    "zonasul-in-stock": (1, 1, "31.59", None, "Zona Sul", "07898453461072"),
    "zonasul-no-barcode": (1, 1, "13.61", None, "Zona Sul", None),
    "terabyte-pix-and-card": (1, 1, "449.99", "529.40", "Terabyte", "00789129145211"),
    "pichau-pix-and-card": (1, 1, "2299.99", "2705.87", "Pichau", "04719331357368"),
    "magalu-in-stock": (1, 1, "979.00", None, "Magalu", None),
    "nike-in-stock": (1, 1, "455.99", None, "Nike", None),
    "zara-sizes": (1, 1, "179.00", None, "Zara", None),
    "adidas-in-stock": (1, 1, "79.99", None, "adidas", None),
    "etsy-in-stock": (1, 1, "237.03", None, "Walletree", None),
    "stockx-in-stock": (1, 1, "49", None, "StockX", "00194502876086"),
}


@pytest.mark.parametrize("name", EXPECTED)
def test_first_offer(name: str) -> None:
    total, in_stock, price, card, seller, code = EXPECTED[name]
    offers = STORES[store_of(name)].read(PAGES[name])
    assert (len(offers), sum(o.in_stock for o in offers)) == (total, in_stock)
    first = offers[0]
    assert (first.price, first.gtin) == (Decimal(price), code)
    assert first.card_price == (Decimal(card) if card else None)
    assert seller in (first.seller, None)


def test_pix_and_card_prices_are_not_mixed() -> None:
    offers = [o for o in STORES["decathlon"].read(PAGES["decathlon-pix-and-card"]) if o.in_stock]
    assert {(o.price, o.card_price) for o in offers} == {(Decimal("142.49"), Decimal("149.99"))}


@pytest.mark.parametrize("name", [n for n in PAGES if n.endswith("-sold-out") and "size" not in n])
def test_sold_out(name: str) -> None:
    (offer,) = STORES[store_of(name)].read(PAGES[name])
    assert (offer.in_stock, offer.price, offer.card_price) == (False, None, None)


def test_price_meta_tag_of_a_sold_out_size_is_ignored() -> None:
    page = PAGES["epoca-size-sold-out"]
    assert re.search(r'product:price:amount" content="169"', page)
    assert all(o.price != Decimal(169) for o in STORES["epoca"].read(page))


def test_sold_out_is_not_a_price_of_zero() -> None:
    page = PAGES["carrefour-sold-out"]
    assert '"price": 0' in page
    (offer,) = STORES["carrefour"].read(page)
    assert not offer.in_stock and offer.price is None


# The sizes on sale, typed by hand from the size buttons that are not crossed out.
ON_SALE = {
    "hering-size-sold-out": {"P", "M"},
    "hering-every-size-sold-out": set(),
    "lupo-size-sold-out": {"P (38 a 40)", "G (46 a 48)"},
    "lupo-first-size-sold-out": {"G (09 a 11 anos)", "GG (12 a 14 anos)"},
    "lupo-every-size-sold-out": set(),
}


@pytest.mark.parametrize("name", ON_SALE)
def test_sizes_on_sale(name: str) -> None:
    offers = STORES[store_of(name)].read(PAGES[name])
    assert {o.variant for o in offers if o.in_stock} == ON_SALE[name]
    assert any(not o.in_stock for o in offers)


def test_a_selected_size_is_sold_out_when_the_button_says_so() -> None:
    # Lupo does not cross out the size that is selected, not even when every size is gone.
    page = PAGES["lupo-every-size-sold-out"]
    assert page.count("checked") and "Adicionar à sacola" not in page
    assert not any(o.in_stock for o in STORES["lupo"].read(page))


def test_the_pix_price_must_match_the_discount_beside_it() -> None:
    page = PAGES["ultrafarma-pix-and-card"]
    assert page.count("(3% desconto)") == 1
    with pytest.raises(LayoutChanged, match="Pix price"):
        STORES["ultrafarma"].read(page.replace("(3% desconto)", "(5% desconto)"))


def test_a_product_sold_only_in_the_physical_store_is_refused() -> None:
    # Seen on Ultrafarma: "Em estoque" on display, for a product that the site itself does not sell.
    page = PAGES["ultrafarma-pix-and-card"].replace("schema.org/InStock", "schema.org/OutOfStock")
    with pytest.raises(LayoutChanged, match="stock disagrees"):
        STORES["ultrafarma"].read(page)


@pytest.mark.parametrize("name", ["decathlon-size-sold-out", "dafiti-size-sold-out", "epoca-size-sold-out"])
def test_each_size_has_its_own_stock(name: str) -> None:
    offers = STORES[store_of(name)].read(PAGES[name])
    assert {o.in_stock for o in offers} == {True, False}
    assert all((o.price is None) != o.in_stock for o in offers)


def test_a_store_only_product_is_refused() -> None:
    page = PAGES["panvel-discount"].replace("schema.org/InStock", "schema.org/InStoreOnly")
    with pytest.raises(LayoutChanged, match="InStoreOnly"):
        STORES["panvel"].read(page)


@pytest.mark.parametrize("name", PAGES)
def test_another_page_is_never_read_as_a_product(name: str) -> None:
    for page in ("", "<html></html>", "<h1>Produto esgotado</h1>"):
        with pytest.raises(LayoutChanged):
            STORES[store_of(name)].read(page)


@pytest.mark.parametrize("text", ["", "2.399,99", "R$ 2399", "R$ 1.23,00", "US$ 10,00", "ou 3x de R$ 10,00"])
def test_brl_refuses(text: str) -> None:
    with pytest.raises(LayoutChanged):
        brl(text)


def test_brl_and_number() -> None:
    assert brl("R$ 2.399,99") == number("2399.99") == number(2399.99) == Decimal("2399.99")
    for bad in (None, True, "1.999", "NaN", "abc", 10.123):
        with pytest.raises(LayoutChanged):
            number(bad)


def test_availability_is_a_closed_list() -> None:
    assert available("https://schema.org/InStock") and not available("http://schema.org/OutOfStock")
    for bad in (None, "", "InStock", "https://schema.org/PreOrder", "https://schema.org/LimitedAvailability"):
        with pytest.raises(LayoutChanged):
            available(bad)


def test_gtin() -> None:
    assert gtin("7896083400607") == "07896083400607"
    assert gtin("7896083400608") is None  # wrong check digit
    assert gtin("2000000000015") is None  # internal code
    assert gtin("0000000000000") is None and gtin(None) is None and gtin("ABC") is None


def test_offer_refuses_contradictions() -> None:
    for in_stock, price in ((True, None), (True, Decimal(0)), (False, Decimal(10))):
        with pytest.raises(LayoutChanged):
            Offer(store="x", sku="1", name="n", in_stock=in_stock, price=price, seller="s" if in_stock else None)


def test_a_space_after_the_seller_is_not_another_seller() -> None:
    page = PAGES["panvel-partner"].replace('"name": "Época Cosméticos"', '"name": "Época Cosméticos "')
    assert page != PAGES["panvel-partner"]
    assert STORES["panvel"].read(page) == STORES["panvel"].read(PAGES["panvel-partner"])


def test_drogaria_sao_paulo_never_takes_the_price_of_a_sold_out_product() -> None:
    page = PAGES["drogariasp-sold-out"]
    assert '"bestPrice": 999987600' in page and "Produto Esgotado" in PAGES["drogariasp-own"]
    with pytest.raises(LayoutChanged, match="stock"):
        STORES["drogariasp"].read(page.replace('"available": false', '"available": true'))


def test_stockx_reads_only_the_cheapest_size() -> None:
    (offer,) = STORES["stockx"].read(PAGES["stockx-in-stock"])
    assert (offer.variant, offer.price) == ("11", Decimal(49))


def test_a_size_without_barcode_does_not_take_the_one_of_the_product() -> None:
    page = PAGES["stockx-in-stock"]
    cheapest = '"description":"11","priceCurrency":"USD","priceValidUntil":"2026-12-24T03:00:00.000Z","gtin":"'
    assert page.count(cheapest + "194502876086") == 1
    (offer,) = STORES["stockx"].read(page.replace(cheapest + "194502876086", cheapest + "--"))
    assert offer.gtin is None


@pytest.mark.parametrize("name", [n for n, s in STORES.items() if not s.collected])
def test_a_store_never_read_for_real_cannot_be_followed(name: str) -> None:
    with pytest.raises(SystemExit):
        main(["track", name])
