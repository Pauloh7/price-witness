"""Which GitHub issues a daily collection opens and closes. `scripts/store_issues.py` applies them.

One issue per store, so that a store already failing does not hide the next one, and one for a collection that broke.
An issue is closed only by a day that read the store again: a store without readings today proves nothing.
"""

from dataclasses import dataclass

from price_witness.cli import unhealthy
from price_witness.history import History

RUN = "The daily collection"
TAIL = 20


@dataclass(frozen=True)
class Action:
    title: str
    text: str
    close: int | None = None  # the issue to close; None opens one


def title(subject: str) -> str:
    return f"{RUN} did not finish" if subject == RUN else f"{subject}: too few products read"


def problems(
    history: History, names: list[str], minimum: int, today: str, failed: bool, output: str
) -> dict[str, str | None]:
    """What is wrong with each store read today, and with the collection itself. None is all right.

    `output` is what the collection wrote when it failed. One that got to the end lists the stores that read too
    little; without that list, it broke.
    """
    read_today = {row["store"] for row in history.days() if row["day"] == today}
    found = {name: "\n".join(unhealthy(history, [name], minimum)) or None for name in names if name in read_today}
    lines = output.strip().splitlines()
    bad = {problem for problem in found.values() if problem}
    broke = failed and not (bad and bad <= set(lines))
    return {**found, RUN: ("\n".join(lines[-TAIL:]) or "no output") if broke else None}


def plan(found: dict[str, str | None], open_issues: dict[str, int], link: str) -> list[Action]:
    """`open_issues` has the number of each open issue, by title."""
    actions = []
    for subject, problem in found.items():
        name = title(subject)
        issue = open_issues.get(name)
        if problem and issue is None:
            quoted = problem.replace("```", "'''")
            text = f"```\n{quoted}\n```\n\nLog: {link}\n\nThe next collection without this problem closes the issue.\n"
            actions.append(Action(name, text))
        elif not problem and issue is not None:
            actions.append(Action(name, f"Back to normal: {link}\n", issue))
    return actions
