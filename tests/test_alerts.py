from datetime import UTC, datetime, timedelta

from price_witness.alerts import RUN, plan, problems, title
from price_witness.history import History
from price_witness.models import Verdict
from price_witness.stores import STORES
from tests.conftest import PAGES

NOON = datetime(2026, 12, 26, 15, tzinfo=UTC)
OFFERS = {
    "panvel": STORES["panvel"].read(PAGES["panvel-discount"]),
    "dafiti": STORES["dafiti"].read(PAGES["dafiti-sizes"]),
}
PANVEL, DAFITI, BROKE = title("panvel"), title("dafiti"), title(RUN)
LOW = "panvel: 0 of 5 products read"


def history(*days: dict[str, bool]) -> History:
    """One day after another: which stores were read, and whether they answered."""
    made = History(":memory:")
    for i, stores in enumerate(days):
        now = NOON + timedelta(days=i)
        for store, answered in stores.items():
            urls = [f"https://{store}/{n}" for n in range(5)]
            made.track(store, urls, now)
            for url in urls:
                made.save(
                    store, url, now, Verdict.OK if answered else Verdict.BLOCKED, OFFERS[store] if answered else []
                )
    return made


def day(made: History, open_issues: dict[str, int], number: int = 0, output: str = "", failed: bool | None = None):
    """What is done with the issues on that day: the title of each one opened, and the number of each one closed."""
    today = History.day_of((NOON + timedelta(days=number)).isoformat())
    failed = bool(output) if failed is None else failed
    found = problems(made, ["panvel", "dafiti"], 80, today, failed, output)
    return [action.close or action.title for action in plan(found, open_issues, "https://run")]


def test_a_store_already_failing_does_not_hide_the_next_one() -> None:
    first, both = {"panvel": False, "dafiti": True}, {"panvel": False, "dafiti": False}
    assert day(history(first), {}, output=LOW) == [PANVEL]
    assert day(history(first, first), {PANVEL: 7}, 1, LOW) == []
    assert day(history(first, both), {PANVEL: 7}, 1, f"{LOW}\ndafiti: 0 of 5 products read") == [DAFITI]


def test_the_issue_is_closed_when_the_store_is_read_again() -> None:
    good = {"panvel": True, "dafiti": True}
    assert day(history({"panvel": False}, good), {PANVEL: 7}, 1) == [7]
    assert day(history(good), {}) == []
    assert day(history({"panvel": True, "dafiti": False}), {PANVEL: 7}, output="dafiti: 0 of 5 products read") == [
        7,
        DAFITI,
    ]


def test_a_store_without_readings_today_proves_nothing() -> None:
    made = history({"panvel": True, "dafiti": True}, {"dafiti": True})
    assert day(made, {PANVEL: 7, DAFITI: 8}, 1) == [8]


def test_a_collection_that_broke_has_its_own_issue() -> None:
    crash = "Traceback (most recent call last):\nValueError: boom"
    good = {"panvel": True, "dafiti": True}
    assert day(history(), {PANVEL: 7}, output=crash) == [BROKE]
    # The stores are still looked at, and a failure without a word is a failure.
    assert day(history({"panvel": False, "dafiti": True}), {DAFITI: 8}, output=crash) == [PANVEL, 8, BROKE]
    assert day(history(good), {}, failed=True) == [BROKE]
    assert day(history(good), {BROKE: 9}, output=crash) == []
    # Stores that read too little are not a collection that broke.
    assert day(history({"panvel": False}), {BROKE: 9}, output=LOW) == [PANVEL, 9]


def test_the_issue_says_what_happened_and_where() -> None:
    found = {"panvel": f"{LOW} ```", RUN: None}
    (action,) = plan(found, {}, "https://run")
    assert LOW in action.text and "https://run" in action.text and action.text.count("```") == 2
