"""The public page: one static HTML file, with every number and sentence computed from the history."""

import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from html import escape

from price_witness.history import History, expected, one_seller, plain

NAMES = {
    "panvel": "Panvel",
    "drogariasp": "Drogaria São Paulo",
    "epoca": "Época Cosméticos",
    "kabum": "KaBuM!",
    "dafiti": "Dafiti",
    "decathlon": "Decathlon",
    "carrefour": "Carrefour",
    "hering": "Hering",
    "lupo": "Lupo",
    "brastemp": "Brastemp",
    "consul": "Consul",
    "telhanorte": "Telhanorte",
    "boticario": "O Boticário",
    "natura": "Natura",
    "ultrafarma": "Ultrafarma",
    "motorola": "Motorola",
    "oceane": "Océane",
    "polishop": "Polishop",
    "arezzo": "Arezzo",
    "renner": "Renner",
    "americanas": "Americanas",
    "tokstok": "Tok&Stok",
    "rihappy": "Ri Happy",
    "zonasul": "Zona Sul",
}
SITES = {
    "adidas": "Adidas",
    "carrefour": "Carrefour",
    "casasbahia": "Casas Bahia",
    "chewy": "Chewy",
    "etsy": "Etsy",
    "leroymerlin": "Leroy Merlin",
    "magalu": "Magazine Luiza",
    "netshoes": "Netshoes",
    "nike": "Nike",
    "pichau": "Pichau",
    "stockx": "StockX",
    "terabyte": "Terabyte",
    "walmart": "Walmart",
    "wayfair": "Wayfair",
    "zara": "Zara",
}
PROTECTIONS = {
    "datadome": "DataDome",
    "human (perimeterx)": "HUMAN (PerimeterX)",
    "kasada": "Kasada",
    "akamai bot manager": "Akamai",
    "cloudflare": "Cloudflare",
}
KINDS = {"captcha": "captcha", "js": "JS check", "redirect": "redirect"}
GROUPS = {
    "read": "Prices read",
    "open": "Front page opens, prices not followed",
    "mid": "Challenge in place of the page",
    "bad": "Refused",
    "none": "No result",
}
RADAR = """<h2>Which protection answers?</h2>
<p>At least one visit a day to the front page of each of these stores, from a GitHub server, with a client that says
it is a program. The status is not enough to tell: a challenge can come with status 200. A protection is identified,
never bypassed. The same store may answer in another way on another visit.
<span class="drop">In the last column: green is a normal page, amber a challenge, red a refusal.</span></p>
"""
SOURCE = "https://github.com/Pauloh7/price-witness"
MAX_DAYS = 30
MAX_PAIRS = 40
MAX_CHANGES = 40
CHART_DAYS = 90
MAX_CHARTS = 6

CSS = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#0b1f1c);--ink:light-dark(#12231f,#e9f3ef);
--soft:light-dark(#54665f,#a5b9b2);--line:light-dark(#d9e3df,#25423c);--bar:light-dark(#0b7a63,#3fb597);
--bad:light-dark(#c2371f,#ff8a73);--mid:light-dark(#b86e00,#e5a23c)}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif}
header{background:#00463c;color:#fff}
header a{color:#e6f5c8}
header>div,main,footer{max-width:1120px;margin:auto;padding:32px max(4vw,16px)}
h1{font-size:clamp(28px,4.4vw,46px);line-height:1.1;margin:0 0 16px;max-width:22em;letter-spacing:-.02em}
h2{font-size:24px;line-height:1.2;margin:40px 0 8px}h2:first-child{margin-top:0}
p{max-width:70ch;margin:0 0 12px}
.soft,footer{color:var(--soft);font-size:14px}
dl{display:flex;flex-wrap:wrap;gap:16px 48px;margin:24px 0 0}
dt{font-size:14px;color:#cfe3d9}dd{margin:0;font-size:32px;font-weight:700;line-height:1.2}
.wide{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
th{font-size:13px;font-weight:600;color:var(--soft);text-align:left;vertical-align:bottom}
th,td{padding:9px 12px 9px 0;border-bottom:1px solid var(--line)}
.n{text-align:right;white-space:nowrap}
a{color:inherit;text-underline-offset:3px}
.gap{width:26%;min-width:120px}
.gap i{display:inline-block;height:10px;background:var(--bar);border-radius:0 4px 4px 0;margin-right:8px}
.days{display:flex;gap:2px}
.days i{width:12px;height:20px;border-radius:2px;background:var(--bar)}
.days .mid{background:var(--mid);height:14px;align-self:end}.days .bad{background:var(--bad);height:7px;align-self:end}
.days .none{background:var(--line);height:7px;align-self:end}
.map{margin:20px 0 48px}
.map section{display:grid;grid-template-columns:200px 1fr;gap:8px 24px;padding:16px 0;border-top:1px solid var(--line)}
.map h3{font-size:16px;line-height:1.3;margin:0}.map h3 b{display:block;font-size:28px;line-height:1.1}
.map ul{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px 16px;list-style:none;margin:0;
padding:0}
.map li{border-left:4px solid var(--bar);padding-left:10px;font-weight:600;line-height:1.35}
.map small{font-weight:400}
.map .open li{border-color:var(--soft)}.map .mid li{border-color:var(--mid)}.map .bad li{border-color:var(--bad)}
.map .none li{border-color:var(--line)}
.charts{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:32px 40px;margin:20px 0 48px}
.charts figure{margin:0;display:flex;flex-direction:column}
.charts figcaption{font-weight:600;line-height:1.35;margin-bottom:auto;padding-bottom:12px}
.charts small{font-weight:400}
.charts b{font-size:22px;line-height:1.2;font-variant-numeric:tabular-nums}
.charts svg{display:block;width:100%;height:96px;margin-top:8px;overflow:visible;border-bottom:1px solid var(--soft)}
.charts path{fill:none;stroke:var(--bar);stroke-width:2;vector-effect:non-scaling-stroke}
.charts .now{stroke-width:9;stroke-linecap:round}
.charts rect{fill:transparent}.charts rect:hover{fill:var(--line);fill-opacity:.6}
.charts .axis{display:flex;justify-content:space-between;font-size:13px;color:var(--soft)}
small{font-size:13px;color:var(--soft);display:block}
@media(max-width:640px){.drop{display:none}table{font-size:14px}small{white-space:normal}td,th{padding-right:8px}
td:first-child{overflow-wrap:anywhere}
.map section{grid-template-columns:1fr}.map h3 b{display:inline;font-size:20px;margin-right:8px}
.map ul{grid-template-columns:1fr 1fr}
.pairs thead{display:none}.pairs tr{display:grid;grid-template-columns:1fr 1fr 1.2fr;padding:10px 0;
border-bottom:1px solid var(--line)}
.pairs td{border:0;padding:2px 10px 2px 0;text-align:left}.pairs td:first-child{grid-column:1/-1}
.pairs .gap{width:auto;min-width:0}}
"""


def _money(cents: int) -> str:
    return f"R$ {cents / 100:,.2f}"


def _day(iso: str) -> str:
    return f"{date.fromisoformat(iso):%b} {date.fromisoformat(iso).day}, {iso[:4]}"


def _name(store: str) -> str:
    return escape(NAMES.get(store, store))


def _link(row: sqlite3.Row, text: str) -> str:
    return f'<a href="{escape(row["url"])}" rel="nofollow noopener">{text}</a>'


def _table(head: list[tuple[str, str]], rows: list[str], kind: str = "") -> str:
    cells = "".join(f'<th scope="col" class="{name}">{text}</th>' for text, name in head)
    return (
        f'<div class="wide"><table class="{kind}"><thead><tr>{cells}</tr></thead><tbody>'
        + "\n".join(rows)
        + "</tbody></table></div>"
    )


@dataclass(frozen=True)
class Pair:
    """The cheapest and the dearest store of a product."""

    low: sqlite3.Row
    high: sqlite3.Row
    # All the stores that sell it have the same seller.
    same_seller: bool

    @property
    def gap(self) -> float:
        return float(1 - self.low["cents"] / self.high["cents"])


def _pairs(history: History, today: str) -> list[Pair]:
    """Each product that was read on sale in two or more stores on the last day."""
    pairs = []
    for _, rows in history.same_product():
        fresh: dict[str, sqlite3.Row] = {}
        for row in rows:
            if history.day_of(row["read_at"]) == today:
                fresh.setdefault(row["store"], row)
        if len(fresh) > 1:
            offers = list(fresh.values())
            pairs.append(Pair(offers[0], offers[-1], one_seller(offers)))
    return pairs


def _comparison(pairs: list[Pair]) -> str:
    ordered = sorted(pairs, key=lambda pair: pair.gap, reverse=True)
    widest = ordered[0].gap or 1
    rows = []
    for pair in ordered[:MAX_PAIRS]:
        low, high, share = pair.low, pair.high, pair.gap
        sellers = (
            f"{escape(low['seller'])}, in both"
            if one_seller((low, high))
            else f"{escape(low['seller'])}; {escape(high['seller'])}"
        )
        rows.append(
            f"<tr><td>{escape(low['name'])}<small>Sold by {sellers}</small></td>"
            f'<td class="n">{_link(low, _money(low["cents"]))}<small>{_name(low["store"])}</small></td>'
            f'<td class="n">{_link(high, _money(high["cents"]))}<small>{_name(high["store"])}</small></td>'
            f'<td class="gap"><i style="width:{share / widest * 60:.1f}%"></i>{share:.1%}</td></tr>'
        )
    head = [("Product", ""), ("Cheapest", "n"), ("Dearest", "n"), ("Difference", "gap")]
    more = f"<p>The {MAX_PAIRS} widest differences of {len(pairs)} are listed.</p>" if len(pairs) > MAX_PAIRS else ""
    return more + _table(head, rows, "pairs")


@dataclass(frozen=True)
class Series:
    """The price of one offer on each day. A day it was sold out has None; a day it was not read is absent."""

    name: str
    store: str
    url: str
    cents: dict[str, int | None]

    @property
    def prices(self) -> list[int]:
        return [c for c in self.cents.values() if c]

    @property
    def spread(self) -> float:
        return max(self.prices) / min(self.prices)


def _series(history: History, since: str) -> list[Series]:
    """One series for each followed address. When its sizes differ, the one whose price moved the most."""
    offers: dict[tuple[str, str, str], list[sqlite3.Row]] = defaultdict(list)
    for row in history.daily(since):
        offers[row["store"], row["url"], row["sku"]].append(row)
    pages: dict[tuple[str, str], Series] = {}
    for (store, url, _), rows in offers.items():
        found = Series(rows[-1]["name"], store, url, {r["day"]: r["cents"] for r in rows})
        if found.prices and ((store, url) not in pages or found.spread > pages[store, url].spread):
            pages[store, url] = found
    return list(pages.values())


def _chart(series: Series, days: list[str]) -> str:
    """A line in steps, from R$ 0. It is cut on the days without a price: nothing is drawn that was not read."""
    width, height, top = 300 / len(days), 96, max(series.prices) * 1.12
    line, hover, before = "", "", None
    for i, day in enumerate(days):
        cents = series.cents.get(day)
        text = _money(cents) if cents else "sold out" if day in series.cents else "no price read"
        hover += (
            f'<rect x="{i * width:.2f}" width="{width:.2f}" height="{height}"><title>{_day(day)}: {text}</title></rect>'
        )
        if cents:
            y = f"{height * (1 - cents / top):.1f}"
            line += f"V{y}" if before else f"M{i * width:.2f} {y}"
            line += f"H{(i + 1) * width:.2f}"
        before = cents
    last_day, last = next((d, c) for d, c in reversed(series.cents.items()) if c)
    x = (days.index(last_day) + 1) * width
    low, high = _money(min(series.prices)), _money(max(series.prices))
    now = _money(last) if last_day == days[-1] else f"{_money(last)} on {_day(last_day)}"
    return (
        f'<figure><figcaption><a href="{escape(series.url)}" rel="nofollow noopener">{escape(series.name)}</a>'
        f"<small>{_name(series.store)}</small></figcaption><b>{now}</b><small>Lowest {low}, highest {high}</small>"
        f'<svg viewBox="0 0 300 {height}" preserveAspectRatio="none" role="img" aria-label="Price from {_day(days[0])}'
        f' to {_day(days[-1])}: lowest {low}, highest {high}, latest {_money(last)}">{hover}<path d="{line}"/>'
        f'<path class="now" d="M{x:.2f} {height * (1 - last / top):.1f}h0"/></svg>'
        f'<div class="axis"><span>{_day(days[0])}</span><span>{_day(days[-1])}</span></div></figure>'
    )


def _charts(history: History, first: str, today: str) -> str:
    """The products whose price moved the most, day by day."""
    end = date.fromisoformat(today)
    since = max(first, (end - timedelta(CHART_DAYS - 1)).isoformat())
    days = [(end - timedelta(i)).isoformat() for i in range((end - date.fromisoformat(since)).days, -1, -1)]
    series = _series(history, since)
    moved = sorted((s for s in series if s.spread > 1), key=lambda s: (-s.spread, s.store, s.url))
    if not moved:
        return ""
    some = f" These are the {MAX_CHARTS} that moved the most." if len(moved) > MAX_CHARTS else ""
    return (
        f"<h2>The prices that moved the most</h2>\n<p>Of {len(series)} products on sale, {len(moved)} changed price"
        f" between {_day(since)} and {_day(today)}, counting the last reading of each day.{some} Every chart starts at"
        " R$ 0. The line is cut on a day without a price: sold out, or not read.</p>\n"
        f'<div class="charts">{"".join(_chart(s, days) for s in moved[:MAX_CHARTS])}</div>\n'
    )


def _changes(history: History, first: str) -> str:
    # The sizes of one product that changed together are one change. Some stores put the size in the name instead.
    groups: dict[tuple[object, ...], list[sqlite3.Row]] = defaultdict(list)
    for row in history.changes():
        groups[tuple(row[k] for k in ("day", "store", "url", "name", "was_cents", "cents"))].append(row)
    changes = list(groups.values())
    if not changes:
        return f"<p>No price or stock has changed since the first reading, on {_day(first)}.</p>"
    rows = []
    for group in changes[:MAX_CHANGES]:
        row, sizes = group[0], ", ".join(r["variant"] for r in group if r["variant"])
        size = f"<small>Size or option: {escape(sizes)}</small>" if sizes else ""
        before = _money(row["was_cents"]) if row["was_in_stock"] else "Sold out"
        after = _money(row["cents"]) if row["in_stock"] else "Sold out"
        both = row["was_in_stock"] and row["in_stock"]
        share = f"{row['cents'] / row['was_cents'] - 1:+.1%}" if both else "stock"
        rows.append(
            f"<tr><td>{_link(row, escape(row['name']))}{size}</td><td>{_name(row['store'])}</td>"
            f'<td class="drop n">{_day(row["day"])}</td>'
            f'<td class="n">{before}</td><td class="n">{after}</td><td class="n">{share}</td></tr>'
        )
    head = [("Product", ""), ("Store", ""), ("Day", "drop n"), ("Before", "n"), ("After", "n"), ("Change", "n")]
    more = f" The latest {MAX_CHANGES} are listed." if len(changes) > MAX_CHANGES else ""
    return f"<p>{len(changes)} change{'s' * (len(changes) > 1)} since {_day(first)}.{more}</p>" + _table(head, rows)


def _health(days: list[sqlite3.Row], history: History) -> str:
    by_store: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for row in days:
        by_store[row["store"]].append(row)
    failures: dict[str, list[str]] = defaultdict(list)
    left = {store: readings[-1]["followed"] - readings[-1]["ok"] for store, readings in by_store.items()}
    for row in history.failures():
        by = f" ({row['protection']})" if row["protection"] else ""
        failures[row["store"]].append(escape(f"{row['pages']} {row['verdict'].replace('_', ' ')}{by}"))
        left[row["store"]] -= row["pages"]
    for store, count in left.items():
        if count > 0:
            failures[store].append(f"{count} not tried")
    rows = []
    for store, readings in sorted(by_store.items()):
        last, cells = readings[-1], ""
        for i, row in list(enumerate(readings, 1))[-MAX_DAYS:]:
            share = row["ok"] / max(1, expected(readings[:i]))
            level = "" if share >= 0.9 else "mid" if share >= 0.5 else "bad"
            cells += f'<i class="{level}" title="{_day(row["day"])}: {row["ok"]} of {row["followed"]} read"></i>'
        rows.append(
            f'<tr><td>{_name(store)}</td><td class="n">{last["ok"]} of {last["followed"]}</td>'
            f"<td>{', '.join(failures[store]) or 'none'}</td>"
            f'<td class="drop"><div class="days">{cells}</div></td></tr>'
        )
    return _table([("Store", ""), ("Products read", "n"), ("Not read", ""), ("Each day", "drop")], rows)


def _answer(row: sqlite3.Row) -> tuple[str, str]:
    """What to call the answer, and its colour in the strip of days."""
    by = PROTECTIONS.get(row["protection"], row["protection"])
    if row["verdict"] == "ok":
        return "Normal page", ""
    kind = f" — {KINDS[row['kind']]}" if row["kind"] in KINDS else ""
    if row["verdict"] == "challenge":
        return f"Challenge by {by}{kind}", "mid"
    if row["verdict"] == "blocked":
        return f"Refused, by {by}" if by else "Refused, protection not identified", "bad"
    return row["verdict"].replace("_", " ").capitalize(), "none"


def _when(visit: sqlite3.Row) -> str:
    return f"{_day(visit['day'])} at {visit['time']}"


def _radar(visits: list[sqlite3.Row]) -> str:
    by_site: dict[str, list[sqlite3.Row]] = defaultdict(list)
    for row in visits:
        by_site[row["site"]].append(row)
    today = visits[-1]["day"]
    latest = [rows[-1] for rows in by_site.values() if rows[-1]["day"] == today]
    refused = sum(row["verdict"] in ("blocked", "challenge") for row in latest)
    changed, rows = 0, []
    order = {"challenge": 0, "blocked": 1, "ok": 2}
    for site, seen in sorted(by_site.items(), key=lambda x: (order.get(x[1][-1]["verdict"], 3), SITES[x[0]])):
        last, before = seen[-1], seen[-2] if len(seen) > 1 else None
        text, _ = _answer(last)
        note = ""
        if before and _answer(before)[0] != text:
            changed += 1
            note = f"<small>Before, on {_when(before)}: {escape(_answer(before)[0])}</small>"
        present = [PROTECTIONS.get(p, p) for p in last["present"].split(", ") if p and p != last["protection"]]
        cells = "".join(
            f'<i class="{_answer(v)[1]}" title="{_when(v)}: {escape(_answer(v)[0])}"></i>' for v in seen[-MAX_DAYS:]
        )
        rows.append(
            f"<tr><td>{escape(SITES[site])}</td><td>{escape(text)}{note}</td>"
            f'<td class="n">{last["http_status"] or "none"}</td>'
            f'<td class="drop">{escape(", ".join(present)) or "none seen"}</td>'
            f'<td class="drop"><div class="days">{cells}</div></td></tr>'
        )
    several = any(len(seen) > 1 for seen in by_site.values())
    news = f" {changed or 'None'} changed since the visit before." if several else ""
    head = [("Store", ""), ("Answer", ""), ("Status", "n"), ("Also present", "drop"), ("Each visit", "drop")]
    return (
        f"<p>{refused} of {len(latest)} stores refused or challenged a plain HTTP client on {_day(today)}.{news}</p>"
        + _table(head, rows)
    )


def _coverage(days: list[sqlite3.Row], history: History) -> str:
    """Every store the project looks at, in the group of its latest result: a reading, or a visit to the front page."""
    groups: dict[str, list[tuple[str, list[str]]]] = {"read": [], "open": [], "mid": [], "bad": [], "none": []}
    present, today = history.present(), days[-1]["day"]
    stores = {row["store"]: row for row in days}
    for store, row in stores.items():
        works = row["day"] == today and row["ok"]
        notes = [f"{row['ok']} of {row['followed']} products" if works else f"No product read on {_day(today)}"]
        notes += [f"{PROTECTIONS.get(p, p)} present" for p in sorted(present.get(store, ()))]
        groups["read" if works else "none"].append((NAMES.get(store, store), notes))
    visits = history.visits()
    for row in {v["site"]: v for v in visits}.values():
        if row["site"] in stores:
            continue
        text, level = _answer(row)
        if row["verdict"] == "ok":
            level = "open"
            seen = [PROTECTIONS.get(p, p) for p in row["present"].split(", ") if p]
            text = f"{' and '.join(seen)} present" if seen else "No protection seen"
        else:
            text = text.removeprefix("Challenge by ").removeprefix("Refused, by ").removeprefix("Refused, ")
        groups[level].append((SITES[row["site"]], [text[0].upper() + text[1:]]))
    total = sum(map(len, groups.values()))
    seen_on = f" The front pages were visited on {_day(visits[-1]['day'])}." if visits else ""
    sections = "".join(
        f'<section class="{level}"><h3><b>{len(groups[level])}</b>{title}</h3><ul>'
        + "".join(
            f"<li>{escape(name)}{''.join(f'<small>{escape(note)}</small>' for note in notes)}</li>"
            for name, notes in sorted(groups[level], key=lambda item: plain(item[0]))
        )
        + "</ul></section>"
        for level, title in GROUPS.items()
        if groups[level]
    )
    return (
        f"<h2>Where it works, and where it is stopped</h2>\n<p>Prices are read in {len(groups['read'])} of the {total}"
        " stores the project looks at. The others get one visit to the front page in each run, and no price is read"
        f' there.{seen_on} A protection is "present" when its script or cookie came with the page.</p>\n'
        f'<div class="map">{sections}</div>'
    )


def _headline(pairs: list[Pair]) -> str:
    if not pairs:
        return "What Brazilian stores charge, checked twice"
    different = sum(not pair.same_seller for pair in pairs)
    return f"Of {len(pairs)} products on sale in two or more stores, {different} have different sellers"


def render(history: History) -> str:
    days = history.days()
    if not days:
        raise SystemExit("nothing collected yet")
    first, today = days[0]["day"], days[-1]["day"]
    pairs = _pairs(history, today)
    latest = [row for row in days if row["day"] == today]
    read, followed = sum(r["ok"] for r in latest), sum(r["followed"] for r in latest)
    number_of_days = len({row["day"] for row in days})
    title = escape(_headline(pairs))
    visits = history.visits()
    radar = f"{RADAR}{_radar(visits)}\n" if visits else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>price-witness: prices of {_day(today)}</title>
<meta name="description" content="{title}. A price is recorded only when two parts of the page agree.">
<style>{CSS}</style>
</head>
<body>
<header><div>
<h1>{title}</h1>
<p>Prices collected on {_day(today)} by <a href="{SOURCE}">price-witness</a>, which records a price only when two
parts of the store's page agree on it.</p>
<dl>
<div><dt>Products read</dt><dd>{read} of {followed}</dd></div>
<div><dt>Stores</dt><dd>{len(latest)}</dd></div>
<div><dt>Days of history</dt><dd>{number_of_days}</dd></div>
</dl>
</div></header>
<main>
{_coverage(days, history)}
{_charts(history, first, today)}<h2>The same product in different stores</h2>
<p>Matched by barcode, never by name. The price is the one paid at once, by Pix when the store offers a discount for
it. When three stores have the product, the cheapest and the dearest are shown. Shipping is not included. These
products are a sample, not the stores' catalogues.</p>
{_comparison(pairs) if pairs else "<p>No product was on sale in two or more stores on this day.</p>"}
<h2>What changed</h2>
{_changes(history, first)}
<h2>Did the stores answer?</h2>
<p>A page that was refused, or whose parts disagree, is counted here. It is never recorded as sold out.
<span class="drop">In the last column, a lower bar is a day with fewer products read.</span></p>
{_health(days, history)}
{radar}</main>
<footer>Independent project, not affiliated with any of these stores. Prices are a record of the day shown and may have
changed; the store's own page is what counts. <a href="{SOURCE}">Code and method</a>.</footer>
</body>
</html>
"""
