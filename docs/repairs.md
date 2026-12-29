# Can a language model repair a reader?

*[Leia em português](repairs.pt-BR.md)* · Back to the [README](../README.md).

Stores change their pages and readers stop working. Here three models tried to repair them, 88 times. **A strict reader did
not make a weak model better, but it kept its mistakes out of the data.** When the request gave rules, the smallest model
recorded wrong facts in 8 of 11 repairs of ordinary readers, and in 0 of 11 of the strict ones of this project, which record
a price only when two parts of the page agree. The two larger models added no wrong fact in either.

Measured on 2026-12-28 with `claude-sonnet-5-6`, `claude-haiku-5-5` and `qwen3:8b`, which ran on a home computer. Every
count here comes from [repairs.csv](repairs.csv), one line for each repair, and every repaired reader is in
[answers.json](../experiments/repairs/answers.json). `python experiments/repairs/judge.py` judges them again. It runs code
that a model wrote, with a short list of what that code may import.

## Results

Column `outcome` of the CSV, 11 repairs in each line:

| Reader | Request | Model | Right | Partial | No repair | Wrong |
|---|---|---|---|---|---|---|
| Strict | with rules | Sonnet | 9 | 2 | 0 | **0** |
| Strict | with rules | Haiku | 8 | 3 | 0 | **0** |
| Strict | with rules | qwen3 | 2 | 2 | 7 | **0** |
| Ordinary | with rules | Sonnet | 7 | 2 | 2 | **0** |
| Ordinary | with rules | Haiku | 9 | 2 | 0 | **0** |
| Ordinary | with rules | qwen3 | 2 | 1 | 0 | **8** |
| Ordinary | plain | Haiku | 8 | 2 | 0 | **1** |
| Ordinary | plain | qwen3 | 1 | 2 | 0 | **8** |

- **Right**: every page of the store is read well, old and new. When the page no longer has the price, right is to refuse.
- **Partial**: the page that was shown is read, and some other page is refused. Nothing false is recorded.
- **No repair**: the page that was shown is still refused.
- **Wrong**: at least one page gives a false price or stock, with no error.

These leave out two pages that the ordinary readers already got wrong before any change: see
[how it was measured](#how-it-was-measured). To change nothing gives 3 right in 11, in both kinds of reader: the price is gone
in 3 cases, and the old readers already refuse them. Of the 46 right repairs, 20 are of those cases.

An [ordinary reader](../experiments/repairs/readers/ordinary) takes each fact from one place on the page. The request with
rules says what the price is, that a missing price is better than a wrong one, and that other products use the new layout
too. For the strict readers it also says to never remove a check. The plain one says only that the scraper stopped working
and must be fixed for the new page. Both texts are in [ask.py](../experiments/repairs/ask.py).

The 0 of qwen3 with strict readers is mostly refusal. In the 8 cases that still had a price, its reader read the page that
was shown in 1, and its 2 right ones are of a price that is gone.

## What went wrong

All 17 wrong repairs are of ordinary readers, 16 from qwen3 and 1 from Haiku. They are of three kinds:

- **Sold out, read as on sale.** In one of the changes, sold-out products of Panvel show their last price, and the page
  that the model received is of a product in stock. The reader that Haiku wrote for the plain request looks for the old
  sold-out notice only, `.unavailable-container__title`, and records two sold-out products as on sale at R$ 87.90. Both
  repairs of qwen3 for this page record the same.
- **On sale, read as sold out.** All 5 saved pages of Drogaria São Paulo have the words "Produto Esgotado" (sold out) in a
  hidden button, on sale or not. In its 10 ordinary repairs for this store, qwen3 decides the stock by that button, as in
  `page.css("p.oos-button::text").get() == "Produto Esgotado"`, and the 10 are wrong.
- **The price of another deal.** Two changes put a lower price before the normal one: for club members, and for who buys
  two. In its 4 ordinary repairs of Panvel for them, qwen3 recorded the lower price, such as 104.50 for 113.59.

## Would a check have caught them?

A tool could accept a repair by itself when the repair reads the page it was made for, still reads the old ones, and lets
through no more [damage](how-it-works.md) than the reader did before. That is the column `gate`:

| Outcome | Repairs | Accepted |
|---|---|---|
| Right, with a price to read | 26 | 26 |
| Partial | 16 | 12 |
| Wrong | 17 | **2** |

**The 2 wrong ones are the sold-out products of Panvel**, one from Haiku and one from qwen3. The check only reads the new
page of a product in stock, and that one is read well. So a page of a sold-out product in the new layout is needed too.

## How it was measured

- **Pages.** The 14 saved pages of Panvel, Drogaria São Paulo and Ultrafarma: on sale, sold out, sold by a partner, and
  sold only in physical stores.
- **Changes.** Five, in [changes.py](../experiments/repairs/changes.py): names changed, a lower price for who buys two, a
  lower price for club members, the price gone, and sold-out products that show a price. Each one breaks both readers, and
  [a test](../tests/test_repairs.py) checks it.
- **What the models received.** The reader, its error, one page in stock before and after the change, and the project's
  files that the reader uses. They did not run any code, and had one attempt. The other pages were used only to judge.
- **Right answers.** They come from the strict readers on the saved pages, which this project tests.
- **Left out: 32 repairs.** Four of the changes to Ultrafarma also took away the word "Pix" from next to the price, by a
  mistake in the test. To refuse was then a fair answer, and Haiku gave it twice. This was found in review, after the
  models had answered, and the four are out for every model. Only the price that is gone is left for that store.
- **Left out: 2 pages.** The ones sold only in physical stores, for the ordinary readers of Panvel and Ultrafarma: these
  readers already got them wrong before any change.

## Limits

- One run for each case, with changes made for this test. Changes made by the stores were not tested.
- Almost all of it comes from two stores, and 10 of the 17 wrong repairs are the same mistake in one of them.
- In two changes of Panvel, no model got a right repair, in 16 attempts. Both rename the sold-out notice, and the page that
  was shown is of a product in stock, so the new name was not in it.
- For Haiku, 1 wrong in 11 with the plain request against 0 in 11 with rules is too little to say that the rules helped.
- Sonnet did not get the plain request.
- The request for a strict reader has one more rule, and is longer, with the helpers that the reader uses. How much of the
  difference comes from this was not measured. The strict readers did not get the plain request.
- The Claude models answered inside a coding agent, three requests at a time, and qwen3 one at a time. This compares the
  readers better than it compares the models.
- No model got its error back to try again.
