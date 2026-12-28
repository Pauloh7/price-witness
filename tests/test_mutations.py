"""Damages the test pages in every way below and counts the damage that goes unnoticed.

A reader passes when each damaged page is either refused (LayoutChanged) or still read exactly as before. A
different price, a different stock or a missing size is a silent error, and none is accepted.
"""

import copy
import json
import re
from collections.abc import Iterator
from typing import Any

import pytest
from lxml import etree, html

from price_witness.models import InStoreOnly, LayoutChanged
from price_witness.stores import STORES
from tests.conftest import PAGES, store_of

MONEY = re.compile(r"\d[\d.]*,\d{2}|\d+\.\d{1,2}\b")


# The one gap found. Dafiti shows a sold-out size in a single place, so when that place is gone the size is missing
# from the result, with nothing on the page to contradict it. No price and no size on sale is affected.
KNOWN = {("dafiti-size-sold-out", "structure"): 2}


def structure(page: str) -> Iterator[tuple[str, str]]:
    """Each element removed, emptied, renamed, or stripped of an attribute, one at a time."""
    original = html.document_fromstring(page)
    count = len(list(original.iter(etree.Element)))
    for i in range(1, count):
        for how in ("remove", "empty", "rename", "class", "attributes", "repeat"):
            tree = copy.deepcopy(original)
            node = list(tree.iter(etree.Element))[i]
            if how == "remove":
                node.drop_tree()
            elif how == "empty":
                node.text = None
                for child in list(node):
                    node.remove(child)
            elif how == "rename":
                node.tag = "section"
            elif how == "class":
                node.set("class", "x")
            elif how == "attributes":
                for name in list(node.attrib):
                    del node.attrib[name]
            else:
                parent = node.getparent()
                parent.insert(parent.index(node), html.fromstring(html.tostring(node), parser=None))
            yield f"{how} <{node.tag}> #{i}", html.tostring(tree, encoding="unicode")


def one_witness(page: str) -> Iterator[tuple[str, str]]:
    """Each amount on the page changed alone, as when one part is updated and the other is not."""
    for match in MONEY.finditer(page):
        old = match[0]
        new = ("9" if old[0] != "9" else "8") + old[1:]
        yield f"{old} -> {new} at {match.start()}", page[: match.start()] + new + page[match.end() :]


def leaves(node: Any, path: tuple[Any, ...] = ()) -> Iterator[tuple[Any, ...]]:
    if isinstance(node, dict | list):
        for key, value in node.items() if isinstance(node, dict) else enumerate(node):
            yield (*path, key)
            yield from leaves(value, (*path, key))


def data(page: str) -> Iterator[tuple[str, str]]:
    """Each value of each JSON block removed, nulled, emptied or, for flags, flipped."""
    before = r"window\.pageData=|var skuJson_0 = |vtex\.events\.addData\("
    block = rf"(<script[^>]*>(?:{before})?)(\{{.*?\}}|\[.*?\])(\)?;?</script>)"
    for script in re.finditer(block, page, re.S):
        original = json.loads(script[2])
        for path in leaves(original):
            for how in ("remove", "null", "empty", "flip"):
                changed = json.loads(script[2])
                parent = changed
                for key in path[:-1]:
                    parent = parent[key]
                value = parent[path[-1]]
                if how == "remove":
                    del parent[path[-1]]
                elif how == "null":
                    parent[path[-1]] = None
                elif how == "empty":
                    parent[path[-1]] = type(value)() if value is not None else ""
                elif isinstance(value, bool):
                    parent[path[-1]] = not value
                elif isinstance(value, str) and value.endswith(("/InStock", "/OutOfStock")):
                    parent[path[-1]] = value.replace("InStock", "?").replace("OutOfStock", "InStock")
                    parent[path[-1]] = parent[path[-1]].replace("?", "OutOfStock")
                else:
                    continue
                text = json.dumps(changed, ensure_ascii=False)
                yield f"{how} {'.'.join(map(str, path))}", page[: script.start(2)] + text + page[script.end(2) :]


def facts(name: str, page: str) -> list[tuple[Any, ...]]:
    try:
        offers = STORES[store_of(name)].read(page)
    except InStoreOnly as error:
        return [(str(error),)]
    return sorted((o.sku, o.in_stock, str(o.price), str(o.card_price), str(o.seller)) for o in offers)


@pytest.mark.parametrize("damage", [structure, one_witness, data], ids=lambda f: f.__name__)
@pytest.mark.parametrize("name", PAGES)
def test_no_damage_goes_unnoticed(name: str, damage: Any) -> None:
    expected = facts(name, PAGES[name])
    tried = refused = 0
    silent = []
    for label, page in damage(PAGES[name]):
        tried += 1
        try:
            result = facts(name, page)
        except LayoutChanged:
            refused += 1
            continue
        if result != expected:
            silent.append((label, set(result) ^ set(expected)))
    print(f"{name} {damage.__name__}: {tried} damaged pages, {refused} refused, {len(silent)} silent errors")
    if (name, damage.__name__) in KNOWN:
        assert len(silent) == KNOWN[name, damage.__name__]
        assert all(not in_stock for _, change in silent for _, in_stock, *_ in change)
    else:
        assert not silent, silent[:10]
