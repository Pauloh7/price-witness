"""Cuts a saved product page down to what its reader looks at, to use as a test fixture.

    python scripts/slim.py <store> <page.html> <fixture.html>

It refuses to write the fixture unless the reader returns the same offers for the full page and the cut one.
"""

import json
import re
import sys
from pathlib import Path

from lxml import etree, html

from price_witness.stores import STORES

KEEP = {
    "panvel": "//h1 | //span[contains(@class,'-price')] | //span[contains(@class,'installments')]"
    " | //*[@data-cy='product-unavailable' or @data-cy='seller-detail']",
    "epoca": "//h1 | //*[@data-snapshot-sku] | //meta[starts-with(@property,'product:')]",
    "drogariasp": "//*[contains(@class,'productName') or contains(@class,'seller-name')]"
    " | //*[contains(@class,'plugin-preco') or contains(@class,'unavailable-button')]"
    " | //*[@itemtype='http://schema.org/Product']/meta[@itemprop='sku' or @itemprop='gtin13']"
    " | //*[@itemtype='http://schema.org/Offer']",
    "carrefour": "//h1 | //span[contains(@class,'text-xl') or contains(@class,'text-lg')] | //p[contains(.,'Vendido')]"
    " | //p[contains(@class,'text-sm')][contains(.,'estoque')]",
    "kabum": "//h1 | //span[contains(@class,'text-2xl') or contains(@class,'line-through')]"
    " | //*[contains(@class,'text-xs')][contains(.,'x R$')]",
    "decathlon": "//h1",
    "dafiti": "//h1 | //*[contains(@class,'catalog-detail-price-')] | //meta[@itemprop]"
    " | //*[@itemtype='http://schema.org/Offer'] | //li[@data-stock]"
    " | //a[contains(@class,'product-seller-name-link')] | //*[@class='stock-available-message']",
    "terabyte": "//h1 | //*[@id='valVista' or @id='valParc'] | //*[contains(@class,'indisponivel')]",
    "pichau": "//h1 | //*[contains(@class,'price_vista') or contains(@class,'price_total')]",
    "magalu": "//h1 | //*[@data-testid='price-value' or @data-testid='seller-label']",
    "nike": "//h1 | //*[@data-testid='main-price' or @data-testid='old-price']",
    "zara": "//h1 | //*[contains(@class,'price-current__amount')]",
    "adidas": "//h1 | //*[@data-testid='product-title'] | //*[contains(@class,'product-description_product-price')]",
    "etsy": "//h1 | //*[@data-buy-box-region='price']",
    "stockx": "//h1",
    "hering": "//h1 | //*[contains(@class,'productDetailsPrice')] | //*[@id='sku-selector-custom']"
    " | //*[@id='add-to-cart-button-pdp']",
    "lupo": "//h1 | //variant-picker | //sale-price | //buy-buttons",
    "brastemp": "//h1 | //*[@data-fs-product-price] | //*[@data-fs-buy-button]"
    " | //*[@data-fs-product-settings-state]/div[1] | //h2[contains(@class,'data-fs-out-of-stock-title')]",
    "telhanorte": "//h1 | //*[contains(@class,'father-quantity-prices')]"
    " | //*[contains(@class,'add-to-cart-button-0-x-buttonText')]",
    "boticario": "//h1 | //strong[normalize-space(.)='Cod:']/.. | //a[@data-cy='buy-button']"
    " | //*[contains(@class,'unavailable') or contains(@class,'notify-me-heading-title')]"
    " | //header[contains(@class,'primary-buy-option-price')]",
    "natura": "//h1 | //p[starts-with(normalize-space(.),'cod. ')] | //*[@id='product-price']"
    " | //button[contains(.,'adicionar à sacola') or contains(.,'me avise')]",
    "ultrafarma": "//h2[contains(@class,'product-title')] | //*[contains(@class,'product-references')]//strong"
    " | //*[contains(@class,'product-details')]",
}
KEEP["consul"] = KEEP["brastemp"]
NEXT_DATA = {"kabum", "epoca", "hering"}
DROP = re.compile(r"(?i)descri|image|review|token|video|breadcrumb|specification|benefits|photo|rating|menu|html")
STATE = "window.pageData="
PHARMACY = {
    "var skuJson_0 = ": (
        "productId name available skus sku skuname bestPrice spotPrice listPrice seller sellerId",
        ";",
    ),
    "vtex.events.addData(": ("productId productEans productName productPriceFrom productPriceTo sellerId", ");"),
}


def cut(node: object) -> object:
    if isinstance(node, dict):
        return {k: cut(v) for k, v in node.items() if not DROP.search(k)}
    if isinstance(node, list):
        return [cut(v) for v in node]
    return node


def items(node: object) -> list[object]:
    if isinstance(node, dict):
        if "ean" in node and "sellers" in node:
            return [
                {
                    k: node[k]
                    for k in ("itemId", "ean", "name", "isAvailable", "offer", "sellerDefault", "sellers")
                    if k in node
                }
            ]
        return [x for v in node.values() for x in items(v)]
    return [x for v in node for x in items(v)] if isinstance(node, list) else []


def script(store: str, element: html.HtmlElement) -> str | None:
    text = element.text or ""
    if element.get("type") == "application/ld+json" and ('"Product' in text or '"ProductGroup' in text):
        return json.dumps(cut(json.loads(text, strict=False)), ensure_ascii=False)
    if store == "telhanorte" and '"AvailableQuantity"' in text:
        keys = ("itemId", "nameComplete", "ean", "unitMultiplier", "AvailableQuantity")
        parts = {k: {x: v[x] for x in keys if x in v} for k, v in json.loads(text).items() if isinstance(v, dict)}
        return json.dumps({k: v for k, v in parts.items() if v}, ensure_ascii=False)
    if element.get("id") == "ng-state":
        return json.dumps({"productState": cut(json.loads(text)["productState"])}, ensure_ascii=False)
    if element.get("id") == "__NEXT_DATA__" and store in NEXT_DATA:
        props = json.loads(text)["props"]["pageProps"]
        if store == "kabum":
            props = {"product": cut(props["product"])}
        elif store == "hering":
            sizes = props["data"]["product"]["customProduct"]["items"]
            props = {"data": {"product": {"customProduct": {"items": cut(sizes)}}}}
        else:
            content = cut(props["data"]["ProductContent"]["content"])
            props = {"data": {"ProductContent": {"content": content}}}
        return json.dumps({"props": {"pageProps": props}}, ensure_ascii=False)
    if store == "decathlon" and STATE in text:
        data, _ = json.JSONDecoder().raw_decode(text, text.index(STATE) + len(STATE))
        return STATE + json.dumps({"items": cut(items(data))}, ensure_ascii=False) + ";"
    for start, (keys, end) in PHARMACY.items() if store == "drogariasp" else ():
        if start + "{" in text:
            data, _ = json.JSONDecoder().raw_decode(text, text.index(start) + len(start))
            data = {k: v for k, v in data.items() if k in keys.split()}
            if "skus" in data:
                data["skus"] = [{k: v for k, v in sku.items() if k in keys.split()} for sku in data["skus"]]
            return start + json.dumps(data, ensure_ascii=False) + end
    return None


def slim(store: str, page: str) -> str:
    tree = html.document_fromstring(page)
    keep = {e for x in tree.xpath(KEEP[store]) for e in [x, *x.iterancestors(), *x.iterdescendants()]}
    for element in list(tree.iter(etree.Element)):
        if element.tag == "script":
            text = script(store, element)
            if text is not None:
                element.text = text.replace("</", "<\\/")
                keep |= {element, *element.iterancestors()}
    for element in list(tree.iter(etree.Element, etree.Comment)):
        if element not in keep and element.getparent() is not None:
            element.drop_tree()
    return html.tostring(tree, encoding="unicode", doctype="<!DOCTYPE html>") + "\n"


def main() -> None:
    store, source, target = sys.argv[1:]
    page = Path(source).read_text("utf-8")
    result = slim(store, page)
    if STORES[store].read(result) != STORES[store].read(page):
        raise SystemExit(f"{source}: the cut page reads differently, nothing written")
    Path(target).write_text(result, "utf-8", newline="\n")
    print(f"{target}: {len(page)} -> {len(result)} characters")


if __name__ == "__main__":
    main()
