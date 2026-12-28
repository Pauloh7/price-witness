"""Opens and closes the GitHub issues about a daily collection, by the rules in `price_witness/alerts.py`.

    python scripts/store_issues.py prices.db --fail-under 80 --outcome failure --output problems.txt --link <run>

It uses the `gh` command. With `--dry-run` it reads the open issues and only prints what it would do.
"""

import argparse
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from price_witness.alerts import plan, problems
from price_witness.history import History
from price_witness.stores import STORES


def gh(*args: str, text: str | None = None) -> str:
    return subprocess.run(["gh", *args], input=text, stdout=subprocess.PIPE, encoding="utf-8", check=True).stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("db")
    parser.add_argument("--fail-under", type=int, required=True)
    parser.add_argument("--outcome", required=True, help="how the collection step ended")
    parser.add_argument("--output", type=Path, required=True, help="what it wrote to the error output")
    parser.add_argument("--link", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    today = History.day_of(datetime.now(UTC).isoformat())
    output = args.output.read_text("utf-8") if args.output.exists() else ""
    failed = args.outcome != "success"
    found = problems(History(args.db), list(STORES), args.fail_under, today, failed, output)
    # Only the ones the workflow opened: in a public repository, anyone can open an issue with the same title.
    # The author is checked here because `--app github-actions` finds none of them.
    listed = gh("issue", "list", "--state", "open", "--limit", "1000", "--json", "number,title,author")
    ours = [issue for issue in json.loads(listed) if issue["author"]["login"] == "app/github-actions"]
    print(f"{len(ours)} issues of the workflow are open")
    actions = plan(found, {issue["title"]: issue["number"] for issue in ours}, args.link)
    for action in actions:
        print(f"close #{action.close}: {action.title}" if action.close else f"open: {action.title}")
        if args.dry_run:
            print(action.text)
        elif action.close:
            gh("issue", "comment", str(action.close), "--body-file", "-", text=action.text)
            gh("issue", "close", str(action.close))
        else:
            gh("issue", "create", "--title", action.title, "--body-file", "-", text=action.text)
    print(f"{len(actions)} issues opened or closed")


if __name__ == "__main__":
    main()
