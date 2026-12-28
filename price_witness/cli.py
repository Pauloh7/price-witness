"""Command line: track products, collect their prices, and report."""

import argparse
import random
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx

from price_witness import page
from price_witness.collect import Result, collect, product_urls
from price_witness.fetch import Client
from price_witness.history import History, expected, one_seller
from price_witness.models import LayoutChanged, Verdict
from price_witness.pairs import suggest
from price_witness.radar import visit_all
from price_witness.stores import STORES

# Pages saved per store in one collection. A few show what the store sent; all of them would be too much to keep.
KEPT = 3


def _each[T](names: list[str], work: Callable[[str], T]) -> dict[str, T]:
    """Runs the stores at the same time; inside a store there is only one request at a time."""
    with ThreadPoolExecutor(len(names)) as pool:
        return dict(zip(names, pool.map(work, names), strict=True))


def _find(names: list[str], files: int, seed: int | None) -> dict[str, list[str]]:
    """Addresses from each store's sitemaps. A store that fails is reported and left out."""

    def find(name: str) -> list[str] | str:
        try:
            with Client(STORES[name].host) as client:
                return product_urls(client, STORES[name], files, random.Random(seed))
        except (httpx.HTTPError, LayoutChanged) as error:
            return f"{type(error).__name__}: {str(error).splitlines()[0]}"

    found = {}
    for name, result in _each(names, find).items():
        if isinstance(result, str):
            print(f"{name}: sitemap not read ({result})")
        else:
            found[name] = result
    return found


def track(history: History, names: list[str], count: int, files: int, seed: int | None) -> None:
    for name, urls in _find(names, files, seed).items():
        chosen = random.Random(seed).sample(urls, min(count, len(urls)))
        print(f"{name}: {history.track(name, chosen, datetime.now(UTC))} new products followed")


def track_pairs(history: History, names: list[str], count: int, files: int, seed: int | None) -> None:
    first, second = names
    found = _find(names, files, seed)
    if len(found) < 2:
        return
    pairs = suggest(found[first], found[second], count)
    now = datetime.now(UTC)
    history.track(first, [a for a, _ in pairs], now)
    history.track(second, [b for _, b in pairs], now)
    print(f"{len(found[first])} x {len(found[second])} addresses, {len(pairs)} pairs to check by barcode")


def _keep(folder: Path, name: str, results: list[Result]) -> None:
    """Saves the first pages of a store that could not be read, and which address and reason each one has.

    A 404 is left out: the product is gone, and the page says nothing about the reader.
    """
    failed = [r for r in results if r.html and r.verdict is not Verdict.NOT_FOUND][:KEPT]
    if not failed:
        return
    folder.mkdir(parents=True, exist_ok=True)
    lines = []
    for i, r in enumerate(failed, 1):
        (folder / f"{name}-{i}.html").write_text(r.html, "utf-8", newline="")
        lines.append(f"{name}-{i}.html\t{r.verdict}\t{r.status}\t{r.reason}\t{r.url}\n")
    (folder / f"{name}.tsv").write_text("".join(lines), "utf-8", newline="")


def run(history: History, names: list[str], keep: Path | None = None) -> None:
    tracked = {name: history.tracked(name) for name in names}
    names = [name for name in names if tracked[name]]
    if not names:
        print("nothing tracked yet: run `price-witness track` first")
        return

    # Every reading has the time the run began: one that goes past midnight is still the collection of a single day.
    now = datetime.now(UTC)

    def read(name: str) -> list[Result]:
        # One connection per store, and each page saved as it arrives: a crash loses nothing already read.
        mine, results = History(history.path), []
        with Client(STORES[name].host) as client:
            for r in collect(client, STORES[name], tracked[name]):
                mine.save(name, r.url, now, r.verdict, r.offers, r.status, r.protection, r.present, r.reason)
                results.append(r)
        mine.close()
        if keep:
            _keep(keep, name, results)
        return results

    for name, results in _each(names, read).items():
        for r in results:
            if not r.offers:
                print(f"  {name} {r.verdict} {r.protection or ''} {r.reason} {r.url}")
        counts = Counter(str(r.verdict) for r in results)
        skipped = len(tracked[name]) - len(results)
        print(f"{name}: {dict(counts)}" + (f", {skipped} not tried after the refusals" if skipped else ""))


def radar(history: History) -> None:
    for visit in visit_all(lambda host: Client(host)):
        history.save_visit(visit, datetime.now(UTC))
        seen = visit.page.diagnosis
        print(f"{visit.site:12} {visit.page.status} {seen.verdict:12} {seen.acted or '-':20} {', '.join(seen.present)}")


def unhealthy(history: History, names: list[str], minimum: int) -> list[str]:
    """Stores where the last run read nothing, or less than `minimum`% of the products it should have."""
    by_store: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for row in history.days():
        by_store[row["store"]].append(row)
    bad = []
    for name in names:
        if not (days := by_store.get(name)):
            continue
        last = history.last_run(name)
        wanted = max(1, expected([*days[:-1], last]))  # with nothing left to read, 0 is still too little
        if last["ok"] * 100 < minimum * wanted:
            gone = f", {last['gone']} gone" if last["gone"] else ""
            bad.append(f"{name}: {last['ok']} of {last['followed']} products read{gone}")
    return bad


def report(history: History) -> None:
    for row in history.summary():
        print(f"{row['store']:10} {row['verdict']:15} {row['protection'] or '':20} {row['pages']}")
    matches = history.same_product()
    same = sum(one_seller(rows) for _, rows in matches)
    print(f"\n{len(matches)} products on sale in more than one store, by barcode; {same} from the same seller in all")
    for code, rows in matches:
        print(f"\n{code}  {rows[0]['name']}")
        for row in rows:
            card = row["card_cents"] or row["cents"]
            note = f", R$ {card / 100:.2f} by card" if card != row["cents"] else ""
            print(f"    R$ {row['cents'] / 100:>9.2f}  {row['store']:10} sold by {row['seller']}{note}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="price-witness", description=__doc__)
    parser.add_argument("--db", default="prices.db", help="SQLite file with the history")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("track", "pick random products from the sitemaps and follow them"),
        ("pairs", "follow products that look the same in two stores"),
    ):
        command = commands.add_parser(name, help=text)
        command.add_argument("stores", nargs=2 if name == "pairs" else "+", choices=list(STORES))
        command.add_argument("--count", type=int, default=10)
        command.add_argument("--files", type=int, default=1, help="how many product sitemaps to read per store")
        command.add_argument("--seed", type=int)
    command = commands.add_parser("collect", help="read every followed product once")
    command.add_argument("stores", nargs="*", help="only these stores")
    command.add_argument("--fail-under", type=int, default=0, metavar="PERCENT", help="exit 1 if a store reads less")
    command.add_argument("--keep-failed", type=Path, metavar="FOLDER", help="save some of the pages not read")
    commands.add_parser("radar", help="visit the front page of 15 stores once, to see which protection answers")
    commands.add_parser("page", help="write the public page").add_argument("folder")
    commands.add_parser("report", help="latest verdicts, and the same product across stores")
    args = parser.parse_args(argv)

    history = History(args.db)
    if args.command in ("track", "pairs"):
        action = track if args.command == "track" else track_pairs
        action(history, args.stores, args.count, args.files, args.seed)
    elif args.command == "collect":
        run(history, args.stores or list(STORES), args.keep_failed)
        if bad := unhealthy(history, args.stores or list(STORES), args.fail_under):
            raise SystemExit("\n".join(bad))
    elif args.command == "radar":
        radar(history)
    elif args.command == "page":
        folder = Path(args.folder)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(page.render(history), "utf-8", newline="\n")
    else:
        report(history)


if __name__ == "__main__":
    main()
