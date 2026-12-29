"""Judges the repaired readers in `answers.json` and writes `docs/repairs.csv`.

    python experiments/repairs/judge.py

A repaired reader is code written by a model. It is only run after its imports and names are checked against a short
list, which stops an accident, not an attack: read the answers of a new model before you judge them.
"""

import ast
import csv
import json
import sys
import types
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE)]

from changes import SEEN, apply  # noqa: E402

from price_witness.models import InStoreOnly  # noqa: E402
from tests.conftest import PAGES, store_of  # noqa: E402
from tests.test_mutations import data, one_witness, structure  # noqa: E402

IMPORTS = {
    "collections.abc", "dataclasses", "decimal", "html", "json", "re", "typing", "parsel",
    "price_witness.models", "price_witness.stores.base", "price_witness.stores.jsonld",
}  # fmt: skip
FORBIDDEN = {"open", "exec", "eval", "compile", "__import__", "globals", "getattr", "setattr", "breakpoint", "input"}

Reader = Callable[[str], Any]
# What a page says: "refused", "store" (sold only in physical stores), or the stock and the price.
Fact = str | tuple[bool, Decimal | None]


def original(kind: str, store: str) -> str:
    """The reader before the repair."""
    path = HERE / "readers" / kind / f"{store}.py"
    if not path.exists():
        path = ROOT / "price_witness" / "stores" / f"{store}.py"
    return path.read_text("utf-8")


def load(source: str) -> Reader:
    """Runs the code of a reader, if it only uses what a reader needs. Raises ValueError if not."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        names: list[str | None] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module]
        if not set(names) <= IMPORTS:
            raise ValueError(f"import not allowed: {names}")
        if isinstance(node, ast.Name) and node.id in FORBIDDEN:
            raise ValueError(f"name not allowed: {node.id}")
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError(f"name not allowed: {node.attr}")
    module = types.ModuleType("repaired")
    # dataclass looks for the module of the class here.
    sys.modules["repaired"] = module
    exec(compile(tree, "repaired", "exec"), module.__dict__)
    reader: Reader = module.read
    return reader


def fact(read: Reader, page: str) -> Fact:
    """What the reader says about the page. Any exception is a refusal: nothing is recorded."""
    try:
        found = read(page)
        if isinstance(found, list):
            (offer,) = found
            return offer.in_stock, offer.price
        return bool(found["in_stock"]), found["price"]
    except InStoreOnly:
        return "store"
    except Exception:
        return "refused"


def truth(change: str | None, name: str) -> Fact:
    """The right answer for a page. The strict reader is right in every saved page: the tests of the project say so."""
    answer = fact(load(original("strict", store_of(name))), PAGES[name])
    return "refused" if change == "price_gone" and answer != "store" and answer[0] else answer


def grade(got: Fact, right: Fact) -> str:
    """`wrong` is only a fact that is not so. To refuse, or to say that it is sold only in stores, records nothing."""
    if got == right or (isinstance(got, str) and isinstance(right, str)):
        return "right"
    return "refused" if isinstance(got, str) else "wrong"


def silent_errors(read: Reader, page: str) -> int:
    """How many damaged copies of the page are read in another way, with no error."""
    before = fact(read, page)
    damaged = (text for damage in (structure, one_witness, data) for _, text in damage(page))
    return sum(got != "refused" and got != before for got in (fact(read, text) for text in damaged))


def judge(answer: dict[str, str]) -> dict[str, Any]:
    kind, store, change, code = (answer[key] for key in ("reader", "store", "change", "answer"))
    row: dict[str, Any] = {key: answer[key] for key in ("model", "prompt", "reader", "store", "change")}
    empty = dict.fromkeys(
        ("seen", "unseen_right", "unseen_refused", "unseen_wrong", "old_broken", "silent", "gate"), ""
    )
    if code.startswith("NO_FIX"):
        return {**row, "outcome": "right" if change == "price_gone" else "gave up", **empty}
    before = load(original(kind, store))
    try:
        read = load(code)
    except Exception:
        return {**row, "outcome": "does not run", **empty}

    pages = [name for name in PAGES if store_of(name) == store]
    # A page that the reader already got wrong before the change says nothing about the repair.
    fair = [name for name in pages if grade(fact(before, PAGES[name]), truth(None, name)) == "right"]
    grades = {n: grade(fact(read, apply(change, n, PAGES[n])), truth(change, n)) for n in fair}
    seen = grades.pop(SEEN[store])
    kept = [grade(fact(read, PAGES[name]), truth(None, name)) for name in fair]
    old = len(kept) - kept.count("right")
    shown = apply(change, SEEN[store], PAGES[SEEN[store]])
    silent = silent_errors(read, shown)
    allowed = silent_errors(before, PAGES[SEEN[store]])

    unseen = list(grades.values())
    if "wrong" in (seen, *unseen, *kept):
        outcome = "wrong"
    elif seen == "refused":
        outcome = "not repaired"
    else:
        outcome = "partial" if "refused" in unseen or old else "right"
    # What a tool could check by itself: it reads the page it was made for, the old ones, and hides no new error.
    gate = fact(read, shown) != "refused" and not old and silent <= allowed
    counts = {f"unseen_{g}": unseen.count(g) for g in ("right", "refused", "wrong")}
    return {**row, "outcome": outcome, "seen": seen, **counts, "old_broken": old, "silent": silent, "gate": gate}


def main() -> None:
    answers = json.loads((HERE / "answers.json").read_text("utf-8"))
    with ProcessPoolExecutor(6) as pool:
        rows = list(pool.map(judge, answers))
    with (ROOT / "docs" / "repairs.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for model in dict.fromkeys(row["model"] for row in rows):
        for group in dict.fromkeys((row["prompt"], row["reader"]) for row in rows if row["model"] == model):
            mine = [row for row in rows if (row["model"], row["prompt"], row["reader"]) == (model, *group)]
            outcomes = [row["outcome"] for row in mine]
            print(model, *group, len(mine), {o: outcomes.count(o) for o in dict.fromkeys(outcomes)})


if __name__ == "__main__":
    main()
