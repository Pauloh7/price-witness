"""Command line: track products, collect their prices, and report."""

import argparse
import random
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import httpx

from price_witness.collect import Result, collect, product_urls
from price_witness.fetch import Client
from price_witness.history import History
from price_witness.models import LayoutChanged
from price_witness.pairs import suggest
from price_witness.stores import STORES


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


def run(history: History, names: list[str]) -> None:
    tracked = {name: history.tracked(name) for name in names}
    names = [name for name in names if tracked[name]]
    if not names:
        print("nothing tracked yet: run `price-witness track` first")
        return

    def read(name: str) -> list[Result]:
        # One connection per store, and each page saved as it arrives: a crash loses nothing already read.
        mine, results = History(history.path), []
        with Client(STORES[name].host) as client:
            for r in collect(client, STORES[name], tracked[name]):
                now = datetime.now(UTC)
                mine.save(name, r.url, now, r.verdict, r.offers, r.status, r.protection, r.present, r.reason)
                results.append(r)
        mine.close()
        return results

    for name, results in _each(names, read).items():
        for r in results:
            if not r.offers:
                print(f"  {name} {r.verdict} {r.protection or ''} {r.reason} {r.url}")
        counts = Counter(str(r.verdict) for r in results)
        skipped = len(tracked[name]) - len(results)
        print(f"{name}: {dict(counts)}" + (f", {skipped} not tried after the refusals" if skipped else ""))


def report(history: History) -> None:
    for row in history.summary():
        print(f"{row['store']:10} {row['verdict']:15} {row['protection'] or '':20} {row['pages']}")
    matches = history.same_product()
    same = sum(len({row["seller"] for row in rows}) == 1 for _, rows in matches)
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
    commands.add_parser("collect", help="read every followed product once").add_argument(
        "stores", nargs="*", help="only these stores"
    )
    commands.add_parser("report", help="latest verdicts, and the same product across stores")
    args = parser.parse_args(argv)

    history = History(args.db)
    if args.command in ("track", "pairs"):
        action = track if args.command == "track" else track_pairs
        action(history, args.stores, args.count, args.files, args.seed)
    elif args.command == "collect":
        run(history, args.stores or list(STORES))
    else:
        report(history)


if __name__ == "__main__":
    main()
