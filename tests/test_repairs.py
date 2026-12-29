"""The experiment in `experiments/repairs`: the pages must break the readers, and the judge must be right."""

import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).parents[1] / "experiments" / "repairs"))

from ask import request
from changes import CASES, SEEN, apply
from judge import fact, grade, judge, load, original, truth

from price_witness.stores import STORES
from tests.conftest import PAGES, store_of

NAMES = [name for name in PAGES if store_of(name) in SEEN]


@pytest.mark.parametrize(("store", "change"), CASES)
@pytest.mark.parametrize("kind", ["strict", "ordinary"])
def test_each_change_breaks_the_reader_on_the_page_that_is_shown(kind: str, store: str, change: str) -> None:
    read, name = load(original(kind, store)), SEEN[store]
    assert grade(fact(read, PAGES[name]), truth(None, name)) == "right"
    assert fact(read, apply(change, name, PAGES[name])) == "refused"


@pytest.mark.parametrize("name", NAMES)
def test_the_strict_readers_are_the_ones_of_the_project(name: str) -> None:
    assert truth(None, name) == fact(STORES[store_of(name)].read, PAGES[name])


def test_the_request_does_not_tell_the_answer() -> None:
    text = request("rules", "ordinary", "panvel", "price_for_two")
    assert "price_for_two" not in text and "oos__title" not in text


def test_a_change_keeps_the_words_that_explain_the_price() -> None:
    """Another change took "Pix" from Ultrafarma, and to refuse the page was then the right answer."""
    assert [change for store, change in CASES if store == "ultrafarma"] == ["price_gone"]


@pytest.mark.parametrize("name", [n for n in NAMES if n.endswith("sold-out") and store_of(n) != "ultrafarma"])
def test_a_sold_out_product_can_show_a_price(name: str) -> None:
    page = apply("sold_out_with_price", name, PAGES[name])
    assert "price-now" in page and truth("sold_out_with_price", name) == (False, None)


def _judged(old: str, new: str, change: str) -> dict[str, object]:
    code = original("ordinary", "panvel").replace(old, new)
    case = {"model": "none", "prompt": "rules", "reader": "ordinary", "store": "panvel"}
    return judge({**case, "change": change, "answer": code})


def test_the_judge_accepts_a_good_repair() -> None:
    row = _judged("span.deal-price::text", "span.deal-price::text, .pdp-price:last-child strong::text", "price_for_two")
    assert (row["outcome"], row["old_broken"]) == ("right", 0)


def test_the_judge_finds_a_wrong_price() -> None:
    row = _judged("span.deal-price::text", "span.deal-price::text, .price-now::text", "price_for_two")
    assert (row["outcome"], row["seen"]) == ("wrong", "wrong")


def test_the_judge_finds_a_sold_out_product_read_as_on_sale() -> None:
    row = _judged("span.deal-price::text", "span.deal-price::text, .price-now::text", "sold_out_with_price")
    assert (row["outcome"], row["seen"], row["unseen_wrong"], row["gate"]) == ("wrong", "right", 2, True)


@pytest.mark.parametrize("code", ["import os", "open('x')", "().__class__"])
def test_code_that_a_reader_does_not_need_is_not_run(code: str) -> None:
    with pytest.raises(ValueError, match="not allowed"):
        load(code)


def test_a_refusal_is_never_a_wrong_answer() -> None:
    assert grade("refused", (True, Decimal(1))) == "refused"
    assert grade((True, Decimal(1)), "refused") == "wrong"
