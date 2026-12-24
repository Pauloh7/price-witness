"""Helpers shared by the store readers. Every one of them fails instead of guessing."""

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from parsel import Selector

from price_witness.models import LayoutChanged

AVAILABILITY = {"InStock": True, "OutOfStock": False}
BRL = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})+|\d+),(\d{2})")


def text_of(node: Selector) -> str:
    return " ".join("".join(node.xpath(".//text()").getall()).split())


def only(items: list[Any], what: str) -> Any:
    if len(items) != 1:
        raise LayoutChanged(f"expected one {what}, found {len(items)}")
    return items[0]


def field(data: Any, key: str, kind: type | tuple[type, ...]) -> Any:
    """A required key with the expected type. bool is not accepted as a number."""
    value = data.get(key) if isinstance(data, dict) else None
    if not isinstance(value, kind) or (isinstance(value, bool) and kind is not bool):
        raise LayoutChanged(f"field {key!r} is missing or has another type: {str(value)[:60]!r}")
    return value


def brl(text: str) -> Decimal:
    """Reads 'R$ 2.399,99'. Any other text in the string is an error."""
    match = BRL.fullmatch(text.strip())
    if not match:
        raise LayoutChanged(f"not a price: {text[:60]!r}")
    return Decimal(f"{match[1].replace('.', '')}.{match[2]}")


def number(value: Any) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        raise LayoutChanged(f"not a number: {value!r}")
    try:
        result = Decimal(str(value))
    except InvalidOperation:
        raise LayoutChanged(f"not a number: {value!r}") from None
    # Some stores print 189.90 as 189.89999999999998: that is how a computer writes it, not another price.
    if not result.is_finite() or abs(result - result.quantize(Decimal("0.01"))) > Decimal("0.00000001"):
        raise LayoutChanged(f"not an amount in cents: {value!r}")
    return result.quantize(Decimal("0.01"))


def available(url: Any) -> bool:
    """Only the two known values are accepted: PreOrder, LimitedAvailability and others are not guessed."""
    match = re.fullmatch(r"https?://schema\.org/(\w+)", url) if isinstance(url, str) else None
    if not match or match[1] not in AVAILABILITY:
        raise LayoutChanged(f"unknown availability: {url!r}")
    return AVAILABILITY[match[1]]


def json_lds(page: Selector, kind: str) -> list[dict[str, Any]]:
    """The JSON-LD objects of this type at the top level of the page."""
    found: list[dict[str, Any]] = []
    for script in page.xpath("//script[@type='application/ld+json']/text()").getall():
        try:
            data = json.loads(script, strict=False)
        except json.JSONDecodeError:
            raise LayoutChanged("a JSON-LD block is not valid JSON") from None
        found += [
            x for x in (data if isinstance(data, list) else [data]) if isinstance(x, dict) and x.get("@type") == kind
        ]
    return found


def json_ld(page: Selector, kind: str) -> dict[str, Any]:
    """The only JSON-LD object of this type at the top level of the page."""
    result: dict[str, Any] = only(json_lds(page, kind), f"JSON-LD {kind}")
    return result


def page_props(page: Selector) -> dict[str, Any]:
    """The state that a Next.js page is drawn from."""
    try:
        state = json.loads(only(page.css("script#__NEXT_DATA__::text").getall(), "__NEXT_DATA__"))
        props = state["props"]["pageProps"]
    except (json.JSONDecodeError, KeyError, TypeError):
        raise LayoutChanged("__NEXT_DATA__ has no page") from None
    if not isinstance(props, dict):
        raise LayoutChanged("__NEXT_DATA__ has no page")
    return props


def reais(offer: Any) -> Decimal:
    if field(offer, "priceCurrency", str) != "BRL":
        raise LayoutChanged(f"unexpected currency {offer['priceCurrency']!r}")
    return number(offer.get("price"))


def gtin(value: Any) -> str | None:
    """A barcode with a valid check digit, padded to 14 digits; None when the seller typed something else."""
    digits = value.strip() if isinstance(value, str) else ""
    if not re.fullmatch(r"\d{8}|\d{12,14}", digits) or not int(digits):
        return None
    code = digits.zfill(14)
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(code[:13]))
    # Prefixes 02 and 2x are reserved for a store's internal use: they do not name the same product elsewhere.
    internal = (len(digits) == 13 and digits[0] == "2") or code.startswith("002")
    return code if (10 - total % 10) % 10 == int(code[13]) and not internal else None


def agree(what: str, first: Any, second: Any) -> None:
    if first != second:
        raise LayoutChanged(f"{what} disagrees inside the page: {str(first)[:80]!r} and {str(second)[:80]!r}")
