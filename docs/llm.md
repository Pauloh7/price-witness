# Could a language model replace the readers?

*[Leia em português](llm.pt-BR.md)* · Back to the [README](../README.md).

Not the two tested here. They are small models that run on a home computer, and they read the price and stock of 106
real product pages. The best result was 97 right and **9 wrong, with nothing in the answer to show it**. A simple rule
with no model got 84 right and 4 wrong, and left 18 without an answer.

Measured on 2026-12-26 with `qwen3:8b` and `llama3.1:8b`, on Ollama and an RTX 3070. Every count below comes from
[llm-pages.csv](llm-pages.csv), which has the address of each page, the right answer and what each one said.

## Results

| Who read the page | Right | Did not answer | Wrong |
|---|---|---|---|
| Simple rule: the page's JSON-LD, no model | 84 | 18 | **4** |
| qwen3, visible text only | 83 | 8 | **15** |
| llama3.1, visible text only | 74 | 8 | **24** |
| qwen3, visible text and JSON-LD | 97 | 0 | **9** |
| llama3.1, visible text and JSON-LD | 94 | 4 | **8** |

JSON-LD is the product data that stores put in the page for search engines. "Right" means the stock and the price at
once, within one cent. "Did not answer" is the safe outcome: a missing price is noticed, a wrong one is saved.

## What went wrong

- **A price that was not in the text.** The text of the four Renner pages has no "R$" at all, and both models still gave
  a price in the four. For [a 200 ml product](https://www.lojasrenner.com.br/p/alfaparf-semi-di-lino-diamond-illuminating-mascara-capilar-200ml/-/A-7010706889289-br.lr)
  that costs 102.90, llama3.1 answered 200.00.
- **A price from the questions and answers.** [A Motorola page](https://www.motorola.com.br/kit-smartphone-motorola-moto-g86-512-gb-12-gb-ram-moto-buds-2-1/p)
  says "custa cerca de R$2.249 à vista no PIX" (costs about R$ 2,249). The kit on sale there cost R$ 2,398.50 in its
  JSON-LD, and llama3.1 answered 2,249 even when it received both.
- **The card price instead of the Pix price.** All 4 errors of the simple rule are this one. An example is
  [this toy](https://www.rihappy.com.br/brinquedo-educativo-seninha-minha-primeira-oficina-pakitoys/p): 168.99 in the
  JSON-LD, 160.54 by Pix on the page. With text and JSON-LD, each model repeated 3 of the 4.
- **Sold-out sizes listed as on sale.** In 26 pages with some sizes gone, with text and JSON-LD, qwen3 listed the right
  sizes in 12 and llama3.1 in 2. They included a sold-out one, or something that is not a size, in 7 and in 12.

Checking that the price exists in the page would have caught 2 of the 9 errors of qwen3 with JSON-LD, and none of the 8
of llama3.1.

## Where a model helped

The rule had no answer for 18 pages, from Dafiti, Época, Drogaria São Paulo and Panvel. In the same 18, with text and
JSON-LD:

| | Right | Did not answer | Wrong |
|---|---|---|---|
| qwen3 | 15 | 0 | 3 |
| llama3.1 | 16 | 2 | 0 |

In this sample, the rule first and llama3.1 only for what is left gave 100 right, 2 without an answer and 4 wrong. That
is the best use found here, and 18 pages are too few to call it safe.

With text and JSON-LD, the median time per page was 3.3 seconds for qwen3 and 2.1 for llama3.1. The readers took 0.02
on average, in a separate test with 10 full pages on the same computer.

## How it was measured

- **Pages.** 112 products drawn from this project's history, by type of case: sold out, some sizes gone, every size on
  sale, sold by a partner, Pix and card prices, and a single price. Each page was fetched in full, with the project's
  own client.
- **Left out.** Six: three without the JSON-LD that the reader requires (two at Motorola, one at Océane), two refused by
  Lupo, and one at O Boticário with two valid answers, because that shade was sold out and others were not. That leaves
  106 pages from 22 stores.
- **Right answers.** They come from the readers, which record a price only when two parts of the page agree. The 32
  pages where a model or the rule got a different answer were checked again in the page, and the readers were right in
  all of them.
- **What the models received.** The text, without what the HTML marks as hidden, and the JSON-LD: 12,000 characters per
  page on average, against 569,000 of HTML.
- **The question.** It asks for `null` when the page does not say. A first run was thrown away: the question had
  "1234.56" as an example of format, and that number, or 123.45, came back as the price 6 times.

## Limits

- One run for each model and format, with two small models. No larger model was tested.
- The readers have no score here, because the right answers come from them. Pages that they could not read are out.
- In 2 of its 9 errors, qwen3 found the price and left out the decimal point: 11305 for 113.05. The question asked for
  "digits only and a dot before the cents", and no other wording was tested.
- The pages belong to the stores and are not in the repository. Prices change, so the same address may show another one.
