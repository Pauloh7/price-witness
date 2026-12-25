# price-witness

*[Leia em português](README.pt-BR.md)*

A price monitor that reads 23 Brazilian stores and records a price only when **two parts of the page agree on it**. It
never mistakes a block for a sold-out product.

**[See today's prices](https://pauloh7.github.io/price-witness/)**: a page rebuilt every day from the collected history.

A scraper that breaks loudly is easy to fix. The expensive kind keeps running and saves a wrong number: a price of
zero, the price of another size, "sold out" because a selector found nothing. Here every page ends in one of seven
verdicts, and only `ok` stores offers:

| Verdict | Meaning |
|---|---|
| `ok` | Price, stock and seller were read and confirmed |
| `layout_changed` | The page came, but its parts disagree or something expected is missing |
| `challenge` | A bot protection answered in the store's place, with a test |
| `blocked` | The request was refused |
| `not_found`, `site_error`, `fetch_error` | 404 or 410, another HTTP error, no answer |

## What it found

Run on 2026-12-23: 135 random or paired products, one request every 3 seconds per store.

| Store | Pages | Read | Where the two witnesses are |
|---|---|---|---|
| Panvel | 30 | 30 | JSON-LD, page state, price on display |
| Época Cosméticos | 30 | 30 | page state, block shown for each size |
| KaBuM! | 25 | 25 | JSON-LD, page state, price on display |
| Dafiti | 25 | 25 | microdata, price on display, size buttons |
| Decathlon | 25 | 24 | JSON-LD, page state |

The page that was refused, a kit, had two different barcodes.

**Eight more stores, one reader.** They all describe the product in JSON-LD, so they share
[`jsonld.py`](price_witness/stores/jsonld.py), and [`shops.py`](price_witness/stores/shops.py) says where each page
shows its price and its stock. Run on 2026-12-23, 20 products per store drawn from the sitemaps:

| Store | Pages | Read | What confirms the JSON-LD |
|---|---|---|---|
| Hering | 20 | 20 | price on display, size buttons, buy button |
| Lupo | 20 | 20 | price on display, size buttons, buy button |
| Natura | 20 | 20 | price on display, buy button |
| Brastemp | 20 | 19 | price on display, stock state, buy button |
| Telhanorte | 20 | 19 | second JSON-LD product, page state, Pix and card prices on display |
| Ultrafarma | 20 | 19 | card price on display, and the Pix price against its discount |
| Boticário | 20 | 18 | price on display, and the one inside the buy button |
| Consul | 20 | 18 | price on display, stock state, buy button |

Of the seven that were not read, three were sold by another seller inside Brastemp's and Consul's sites. Two were at
Boticário: a page with 13 buy buttons instead of one, and a refusal with status 403 (`blocked`).
One, at Ultrafarma, was "in stock" on display and `OutOfStock` in the data. The last, at Telhanorte, listed three
quantities. Since 2026-12-24 the daily collection follows 30 products of each of these stores.

**Nine more.** Motorola, Océane, Polishop, Arezzo and Renner are in
[`states.py`](price_witness/stores/states.py): their second witness is the state that the page is drawn from. The other
four are in `shops.py`. Run on 2026-12-24, 20 products per store drawn from the sitemaps:

| Store | Pages | Read | What confirms the JSON-LD |
|---|---|---|---|
| Arezzo | 20 | 20 | page state, size by size |
| Océane | 20 | 20 | page state, and the amount to pay by Pix |
| Polishop | 20 | 20 | page state, and the cart it simulates |
| Ri Happy | 20 | 20 | card and Pix prices on display, buy button |
| Zona Sul | 20 | 20 | price on display, buy button |
| Tok&Stok | 20 | 19 | page state, card and Pix prices on display |
| Renner | 20 | 18 | page state, buy button |
| Motorola | 20 | 17 | page state, and the amount to pay by Pix |
| Americanas | 20 | 2 | price on display, sold-out notice, Pix discount in the page state |

Of the 20 Americanas addresses, 18 answered 404: its sitemap lists products that are gone. Three Motorola pages had no
JSON-LD. Tok&Stok had a product "available" with none left. At Renner, one product was discontinued and the other was a
store tester for R$ 0.02 with no buy button. Since 2026-12-24 the daily collection follows 30 products of each of these
stores, drawn the same way and kept only if the page could be read.

**Five stores answered and were left out.** Mizuno, Olympikus and Osklen advertise a discount for paying by Pix, and the
page does not say how much the product costs with it: the full price would be recorded as the Pix price. Riachuelo names
the seller only after JavaScript runs, and none of its 37 pages was sold out. Pague Menos has the price in the JSON-LD and
in copies of it, with nothing to confirm it.

**The same product in two stores was usually the same seller.** Panvel and Época had 14 products in common on sale,
matched by barcode. In 12 of them the seller on Panvel's site was Época itself. In all 12, Panvel's price was equal to
the cent to Época's card price, while Época's own site charged 5% less by Pix.

**Two pharmacies, often one seller, and still two prices.** Drogaria São Paulo was added later on 2026-12-23, with 60
products chosen because their address looks like one of Panvel's. All 60 were read, and 45 were on sale in both stores
with the same barcode ([history of the readings](https://github.com/Pauloh7/price-witness/blob/data/prices.sql)). In 25
of the 45 the seller was the same company in both stores: 22 were cheaper at Drogaria São Paulo, 3 cost the same, and
none was cheaper at Panvel. In the other 20, half differed by more than 16%. One seller may be written in two ways, such
as "Kassio Perfumaria" and "KASSIO PERFUMARIA", so names are compared without capitals and accents.

**One product has two prices.** The card price was higher than the Pix price in 20 of KaBuM!'s 24 offers in stock, and
in 13 of Decathlon's 63. On Decathlon, the JSON-LD has the Pix price and the page state has the card price under the name `price`.
A monitor that takes one from each store compares different things, so both are stored.

**A sold-out product looks different in every store.** Carrefour's JSON-LD gives it a price of 0. Época's meta tag kept
the price of a size that was gone. Dafiti has the words "Produto Esgotado" (sold out) hidden in the HTML of the products
that are on sale. Panvel removes the offer from the JSON-LD ([test page](tests/data/pages/panvel-sold-out.html)), or
keeps it with a price and `OutOfStock` ([test page](tests/data/pages/panvel-priced-sold-out.html), read on 2026-12-23).
Drogaria São Paulo keeps a price of R$ 9,999,876.00 in the page state ([test
page](tests/data/pages/drogariasp-sold-out.html)).

## Who answered: the store or its bot protection?

The status code is not enough. This is what 15 stores answered to a plain HTTP client on 2026-12-23:

| What came back | Kind of challenge | Stores |
|---|---|---|
| Challenge from DataDome (403) | captcha | Etsy, Leroy Merlin |
| Challenge from HUMAN, formerly PerimeterX (429) | captcha | Wayfair |
| Challenge from Kasada (429) | JS check | Chewy |
| Challenge from Cloudflare (403) | JS check | Carrefour, StockX, Terabyte |
| Challenge from Akamai **with status 200** | redirect | Zara |
| Refusal attributed to Akamai (403) | | Adidas, Magazine Luiza, Nike |
| Refusal, protection not identified (403) | | Pichau |
| Normal page, protection present | | Walmart (HUMAN and Akamai), Casas Bahia, Netshoes (Akamai) |

**The same store may answer differently from one visit to the next.** On 2026-12-23 the same client visited the 15
stores twice from GitHub servers, at [21:24 UTC](https://github.com/Pauloh7/price-witness/actions/runs/51441466683) and
at [21:40 UTC](https://github.com/Pauloh7/price-witness/actions/runs/51443606998); each link has the log with the 15
answers. Three differed. Terabyte: 200, then a Cloudflare challenge. Wayfair: a PerimeterX challenge, then 200. Pichau:
a Cloudflare challenge, then a 403 with no known protection in it. The reason was not established. [The
page](https://pauloh7.github.io/price-witness/) shows one visit a day and what changed since the visit before. A store
that refuses its `robots.txt` is not asked for anything else.

The page opens with a map of all the stores, the 23 whose prices are read and the 15 of these visits. Each one is in
the group of its latest result: prices read, front page open, challenge, refused, or no result.

`diagnose.py` keeps two facts apart: a protection is *present* when its cookie or script comes with a normal page, and
it *acted* when the page is its own. Three kinds of challenge are told apart: a **captcha** a human has to solve, a **JS
check** that runs alone and sets a cookie if the browser passes, and a **redirect** carrying a token. Ten of these
responses, cut down, are in the tests.

The project identifies protections; it does not get around them. A store that refuses twice in a row is left alone
until the next run. That is why Carrefour, whose reader works on saved pages, is not in the results: it answers this client with
a challenge.

## Do the readers really notice?

Fixed pages in a test only prove that the reader works on the day they were saved. So `tests/test_mutations.py`
takes 69 real pages and damages them one element, one amount or one JSON value at a time:

- 47,302 damaged pages
- 9,824 refused, and the others read exactly as before
- 2 silent errors, both of them the same gap: Dafiti shows a sold-out size in a single place, and without it the
  size is missing from the result. No price is affected

This test found real errors while the readers were being written: a missing seller read as "sold out", and a card
price that came from one place only.

## Every day

[`daily.yml`](.github/workflows/daily.yml) reads every followed product and visits the 15 stores of the radar once a day
on a GitHub runner, saves the history as SQL text on the [`data`](https://github.com/Pauloh7/price-witness/tree/data)
branch, and publishes the page. Every reading is kept, but its offers are written only when something in them changed;
the views `readings` and `offers` give each reading in full. The run ends red when a store reads less than 80% of its
products, and what was read is still saved and published. It also opens an issue, one at a time. Up to three of the
pages that could not be read, per store, stay attached to the run for 14 days (`failed-pages`), with the address and the
reason. Every number and sentence about the prices on the page is computed from the history, including the headline.

The page draws the six prices that moved the most in the last 90 days, from R$ 0 and with no JavaScript. A day without a
price, sold out or not read, is a cut in the line: nothing is drawn that was not read.

## Usage

Python 3.12 or later.

```bash
pip install -e ".[dev]"

price-witness track kabum dafiti --count 20      # random products from the sitemaps
price-witness pairs panvel drogariasp --count 30 # products that look the same in two stores
price-witness collect                            # read all of them once; run it again to build the history
price-witness collect --keep-failed failed       # and save up to 3 pages per store that could not be read
price-witness report
price-witness radar                              # see which protection answers in 15 stores
price-witness page site                          # write the public page to site/index.html
```

```
14 products on sale in more than one store, by barcode; 12 from the same seller in all

00079625019940  Real Techniques Kit - 2 Esponjas para Pó Kit
    R$    113.05  epoca      sold by Época Cosméticos, R$ 119.00 by card
    R$    119.00  panvel     sold by Época Cosméticos
```

`pairs` uses the words in the address only to choose what to read. Whether two pages are the same product is decided
by the barcode, with its check digit verified; codes that a store made up for internal use are ignored.

To add a store that has JSON-LD, describe it in `stores/shops.py`. If its price only shows after JavaScript runs, use `stores/states.py`. For any other, write a `read(html) -> list[Offer]` that uses the helpers in
`stores/base.py`. Then add it to `STORES` and save a page with `scripts/slim.py`. The mutation test then covers it with no extra code.

## Limits

- One reading a day: a price that changed and came back between two readings is not seen. GitHub may also delay or skip
  a scheduled run.
- The followed products are a sample, not the stores' catalogues, so the page says nothing about which store is cheaper
  overall.
- Prices are for a visitor who did not log in or inform a postal code. Panvel uses a default one, in Porto Alegre.
  Shipping is not included.
- Outside Panvel, Drogaria São Paulo, Motorola and Océane, the seller's name comes from one place on the page.
- Lupo, Natura, Brastemp and Consul do not name the seller in the JSON-LD, so the store itself is recorded. At Brastemp
  and Consul this requires the buy button to have seller 1.
- Arezzo, Tok&Stok and Zona Sul name no seller anywhere on the page, so the store itself is recorded. Polishop does not
  name it either, and is recorded when the page state has seller 1.
- No sold-out page was found at Renner or Zona Sul, so a page without the buy button is refused. At Renner, only the size
  that the page opens with is read.
- Ultrafarma has products with one price for a single unit and another for several. They are refused, because the Pix
  price on display is the one for several.
- Telhanorte's stock is the one shown to a visitor who did not inform a postal code. Whether it changes with the
  region was not checked.
- KaBuM!, Dafiti, Natura, Ultrafarma, Arezzo, Renner and Tok&Stok do not publish a barcode, so they are not compared with other stores.
- When KaBuM! offers a single card payment, the page shows a third price; the card price is then left empty.
- Dafiti serves two page layouts, and only one is read; the other is reported as `layout_changed`. In an earlier run,
  11 of the 18 addresses drawn from its sitemap answered 404.
- Only the seller chosen by the store is recorded. On 2026-12-23, 4 of the 96 followed products sold by partners at
  Panvel listed another seller, by name and without a price (`sellers` in the page state). None of the 23 Época and 22
  Decathlon products checked had two sellers with stock.
- Two products whose pages never could be read, one at KaBuM! and one at Decathlon, were replaced on 2026-12-23.
- Two controlled medicines at Panvel are reported as `layout_changed`: the page state says `InStoreOnly`, while the page
  shows a price and a button to buy. The page does not say which one is right, so nothing is recorded.
- Eight stores have a reader but cannot be followed: Terabyte, Pichau, Magazine Luiza, Nike, Zara, Adidas, Etsy and
  StockX, marked `collected=False` in [`stores/__init__.py`](price_witness/stores/__init__.py) and left out of the
  choices of `track` and `pairs` in [`cli.py`](price_witness/cli.py). Their 15 test pages are in
  [`tests/data/built`](tests/data/built), typed by hand as noted in [`conftest.py`](tests/conftest.py). The 69 real
  pages above are the ones in [`tests/data/pages`](tests/data/pages).
- [`browser.py`](price_witness/browser.py) is an experiment: no other module imports it (search of the repository on
  2026-12-23).
- `robots.txt` is respected, and a store whose `robots.txt` cannot be read is not collected.

## License

MIT
