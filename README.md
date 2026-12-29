# price-witness

[![CI](https://github.com/Pauloh7/price-witness/actions/workflows/ci.yml/badge.svg)](https://github.com/Pauloh7/price-witness/actions/workflows/ci.yml)
[![Daily collection](https://github.com/Pauloh7/price-witness/actions/workflows/daily.yml/badge.svg)](https://github.com/Pauloh7/price-witness/actions/workflows/daily.yml)

*[Leia em português](README.pt-BR.md)*

A price monitor that reads 23 Brazilian stores every day and records a price only when **two parts of the page agree on
it**. It never mistakes a block for a sold-out product.

**[See today's prices](https://pauloh7.github.io/price-witness/)**

[<picture><source media="(prefers-color-scheme: dark)" srcset="docs/map-dark.png"><img src="docs/map-light.png" alt="The public page on 2026-12-24: 896 of 904 products read in 23 stores, and a map of 38 stores grouped by how each one answered"></picture>](https://pauloh7.github.io/price-witness/)

*The page on 2026-12-24.*

## Why two witnesses

A scraper that breaks loudly is easy to fix. The expensive kind keeps running and saves a wrong number: a price of
zero, the price of another size, "sold out" because a selector found nothing.

So each reader takes the price and the stock from the data inside the page and checks them against what the buyer sees,
or against a second copy of the data. When they disagree, nothing is recorded. Every page ends in one of eight
verdicts, and only `ok` stores offers:

| Verdict | Meaning |
|---|---|
| `ok` | Price and stock were confirmed, and the seller is known |
| `in_store_only` | The store marks the product as sold only in its physical stores, so there is no online price |
| `layout_changed` | The page came, but its parts disagree or something expected is missing |
| `challenge` | A bot protection answered in the store's place, with a test |
| `blocked` | The request was refused |
| `not_found`, `site_error`, `fetch_error` | 404 or 410, another HTTP error, no answer |

## What it found

- **Two stores, one seller.** Of 14 products on sale at both Panvel and Época, 12 were sold by Época in both. Its own
  site charged 5% less by Pix.
- **Sold out looks different everywhere.** One store gives the product a price of 0, another a price of
  R$ 9,999,876.00, and a third has the words "sold out" hidden in the pages of products that are on sale.
- **Status 200 is not proof of a page.** Zara answered a challenge with it.

These are from 2026-12-23. [What each store showed](docs/stores.md) has the results store by store, and the known limits.

## How the readers are tested

A saved page only proves that a reader worked on the day it was saved. So one test takes 69 real pages and damages them
one element, one amount or one value at a time: 45,367 variations, made by the test itself. Each one must be refused or
read exactly as before. Two are not, both for the same known gap, and no price is affected.

## Every day

A GitHub Actions run reads 904 products, saves the history as text on the
[`data`](https://github.com/Pauloh7/price-witness/tree/data) branch and publishes the page. When a store reads less than
80% of its products, the run ends red and opens an issue about it, closed by the next day that reads the store again.
There is no server and no paid service.

It respects `robots.txt`, waits at least 3 seconds between requests to a store, and identifies bot protections without getting
around them.

## Run it

Python 3.12 or later.

```bash
pip install -e ".[dev]"

price-witness track kabum dafiti --count 20      # follow random products from the sitemaps
price-witness collect                            # read all of them once
price-witness report                             # latest results, and the same product across stores
price-witness page site                          # write the public page to site/index.html
```

`price-witness --help` lists the other commands.

## More

- [How it works](docs/how-it-works.md): the damage test, the daily run, matching by barcode, adding a store
- [What each store showed](docs/stores.md): results store by store, stores left out, and limits
- [Who answered: the store or its bot protection?](docs/protections.md): 15 stores and what came back
- [Could a language model replace the readers?](docs/llm.md): two small models on 106 real pages, and what they got wrong
- [Can a language model repair a reader?](docs/repairs.md): 88 repairs by three models, and which ones recorded wrong data

## License

MIT
