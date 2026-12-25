# How it works

*[Leia em português](how-it-works.pt-BR.md)* · Back to the [README](../README.md).

## Do the readers really notice?

Fixed pages in a test only prove that the reader works on the day they were saved. So `tests/test_mutations.py`
takes 69 real pages and damages them one element, one amount or one JSON value at a time:

- 45,367 damaged pages, all made by the test itself from those 69: none is written by hand or kept in the repository
- 8,993 refused, and the others read exactly as before
- 2 silent errors, both of them the same gap: Dafiti shows a sold-out size in a single place, and without it the
  size is missing from the result. No price is affected

This test found real errors while the readers were being written: a missing seller read as "sold out", and a card
price that came from one place only.

## Every day

[`daily.yml`](../.github/workflows/daily.yml) reads every followed product and visits the 15 stores of the radar once a day
on a GitHub runner, saves the history as SQL text on the [`data`](https://github.com/Pauloh7/price-witness/tree/data)
branch, and publishes the page. Every reading is kept, but its offers are written only when something in them changed;
the views `readings` and `offers` give each reading in full. The run ends red when a store reads less than 80% of its
products, and what was read is still saved and published. It also opens an issue, one at a time. Up to three of the
pages that could not be read, per store, stay attached to the run for 14 days (`failed-pages`), with the address and the
reason. Every number and sentence about the prices on the page is computed from the history, including the headline.

The page draws the six prices that moved the most in the last 90 days, from R$ 0 and with no JavaScript. A day without a
price, sold out or not read, is a cut in the line: nothing is drawn that was not read.

## All the commands

```bash
price-witness track kabum dafiti --count 20      # random products from the sitemaps
price-witness pairs panvel drogariasp --count 30 # products that look the same in two stores
price-witness collect                            # read all of them once; run it again to build the history
price-witness collect --keep-failed failed       # and save up to 3 pages per store that could not be read
price-witness report
price-witness radar                              # see which protection answers in 15 stores
price-witness page site                          # write the public page to site/index.html
```

## Same product, by barcode

```
14 products on sale in more than one store, by barcode; 12 from the same seller in all

00079625019940  Real Techniques Kit - 2 Esponjas para Pó Kit
    R$    113.05  epoca      sold by Época Cosméticos, R$ 119.00 by card
    R$    119.00  panvel     sold by Época Cosméticos
```

`pairs` uses the words in the address only to choose what to read. Whether two pages are the same product is decided
by the barcode, with its check digit verified; codes that a store made up for internal use are ignored.

## Adding a store

To add a store that has JSON-LD, describe it in `stores/shops.py`. If its price only shows after JavaScript runs, use
`stores/states.py`. For any other, write a `read(html) -> list[Offer]` that uses the helpers in `stores/base.py`. Then
add it to `STORES` and save a page with `scripts/slim.py`. The mutation test then covers it with no extra code.
