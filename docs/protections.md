# Who answered: the store or its bot protection?

*[Leia em português](protections.pt-BR.md)* · Back to the [README](../README.md).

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
