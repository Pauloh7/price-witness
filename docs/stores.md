# What each store showed

*[Leia em português](stores.pt-BR.md)* · Back to the [README](../README.md).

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
[`jsonld.py`](../price_witness/stores/jsonld.py), and [`shops.py`](../price_witness/stores/shops.py) says where each page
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
[`states.py`](../price_witness/stores/states.py): their second witness is the state that the page is drawn from. The other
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
that are on sale. Panvel removes the offer from the JSON-LD ([test page](../tests/data/pages/panvel-sold-out.html)), or
keeps it with a price and `OutOfStock` ([test page](../tests/data/pages/panvel-priced-sold-out.html), read on 2026-12-23).
Drogaria São Paulo keeps a price of R$ 9,999,876.00 in the page state ([test
page](../tests/data/pages/drogariasp-sold-out.html)).

## Limits

- One reading a day: a price that changed and came back between two readings is not seen. GitHub may also delay or skip
  a scheduled run.
- The followed products are a sample, not the stores' catalogues, so the page says nothing about which store is cheaper
  overall.
- Prices are for a visitor who did not log in or inform a postal code. Panvel uses a default one, in Porto Alegre.
  Shipping is not included.
- Outside Panvel, Drogaria São Paulo, Motorola and Océane, the seller's name comes from one place on the page.
- Lupo, Natura, Brastemp and Consul do not name the seller in the JSON-LD, so the store itself is recorded. At Brastemp
  and Consul this requires the buy button to have seller 1. Another seller is recorded by its code, such as
  `seguroseservicoscns`, when the page state has it as the only one with stock, at the same price. The page gives no
  name for it.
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
- Five of the followed medicines are reported as `in_store_only`, with no price (checked on 2026-12-28). Three are at
  Ultrafarma, which marks them as an exclusive sale of its physical store and has no button to buy. Two are at Panvel:
  the page state says `InStoreOnly`, while the page shows a price and a button to buy. Whether that button leads to an
  order was not checked.
- `robots.txt` is respected, and a store whose `robots.txt` cannot be read is not collected.
