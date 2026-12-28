# O que cada loja mostrou

*[Read in English](stores.md)* · Voltar ao [README](../README.pt-BR.md).

Rodado em 23/12/2026: 135 produtos sorteados ou em pares, um pedido a cada 3 segundos por loja.

| Loja | Páginas | Lidas | Onde estão as duas testemunhas |
|---|---|---|---|
| Panvel | 30 | 30 | JSON-LD, estado da página, preço exibido |
| Época Cosméticos | 30 | 30 | estado da página, bloco exibido para cada tamanho |
| KaBuM! | 25 | 25 | JSON-LD, estado da página, preço exibido |
| Dafiti | 25 | 25 | microdados, preço exibido, botões de tamanho |
| Decathlon | 25 | 24 | JSON-LD, estado da página |

A página recusada, de um kit, tinha dois códigos de barras diferentes.

**Mais oito lojas, um leitor só.** Todas descrevem o produto em JSON-LD, então dividem o
[`jsonld.py`](../price_witness/stores/jsonld.py), e o [`shops.py`](../price_witness/stores/shops.py) diz onde cada página
mostra o preço e o estoque. Rodado em 23/12/2026, com 20 produtos por loja sorteados dos sitemaps:

| Loja | Páginas | Lidas | O que confirma o JSON-LD |
|---|---|---|---|
| Hering | 20 | 20 | preço exibido, botões de tamanho, botão de compra |
| Lupo | 20 | 20 | preço exibido, botões de tamanho, botão de compra |
| Natura | 20 | 20 | preço exibido, botão de compra |
| Brastemp | 20 | 19 | preço exibido, estado do estoque, botão de compra |
| Telhanorte | 20 | 19 | segundo produto em JSON-LD, estado da página, preços no PIX e no cartão exibidos |
| Ultrafarma | 20 | 19 | preço no cartão exibido, e o do PIX contra o desconto dele |
| Boticário | 20 | 18 | preço exibido, e o que está dentro do botão de compra |
| Consul | 20 | 18 | preço exibido, estado do estoque, botão de compra |

Das sete que não foram lidas, três eram vendidas por outro vendedor dentro dos sites da Brastemp e da Consul. Duas
eram do Boticário: uma página com 13 botões de compra em vez de um, e uma recusa com status 403 (`blocked`).
Uma, da Ultrafarma, estava "em estoque" na tela e `OutOfStock` nos dados. A última, da Telhanorte, listava três
quantidades. Desde 24/12/2026 a coleta diária acompanha 30 produtos de cada uma dessas lojas.

**Mais nove.** Motorola, Océane, Polishop, Arezzo e Renner estão no
[`states.py`](../price_witness/stores/states.py): a segunda testemunha delas é o estado a partir do qual a página é
desenhada. As outras quatro estão no `shops.py`. Rodado em 24/12/2026, com 20 produtos por loja sorteados dos sitemaps:

| Loja | Páginas | Lidas | O que confirma o JSON-LD |
|---|---|---|---|
| Arezzo | 20 | 20 | estado da página, tamanho por tamanho |
| Océane | 20 | 20 | estado da página, e o valor a pagar no PIX |
| Polishop | 20 | 20 | estado da página, e o carrinho que ela simula |
| Ri Happy | 20 | 20 | preços no cartão e no PIX exibidos, botão de compra |
| Zona Sul | 20 | 20 | preço exibido, botão de compra |
| Tok&Stok | 20 | 19 | estado da página, preços no cartão e no PIX exibidos |
| Renner | 20 | 18 | estado da página, botão de compra |
| Motorola | 20 | 17 | estado da página, e o valor a pagar no PIX |
| Americanas | 20 | 2 | preço exibido, aviso de esgotado, desconto do PIX no estado da página |

Dos 20 endereços da Americanas, 18 responderam 404: o sitemap dela lista produtos que não existem mais. Três páginas da
Motorola não tinham JSON-LD. A Tok&Stok tinha um produto "disponível" com zero peças. Na Renner, um produto estava
descontinuado e o outro era um testador de loja a R$ 0,02, sem botão de compra. Desde 24/12/2026 a coleta
diária acompanha 30 produtos de cada uma dessas lojas, sorteados do mesmo jeito e mantidos só se a página pôde ser lida.

**Cinco lojas responderam e ficaram de fora.** Mizuno, Olympikus e Osklen anunciam desconto para pagar no PIX, e a página
não diz quanto o produto custa com ele: o preço cheio seria gravado como preço no PIX. A Riachuelo só diz quem vende
depois que o JavaScript roda, e nenhuma das 37 páginas dela estava esgotada. A Pague Menos tem o preço no JSON-LD e em
cópias dele, sem nada que o confirme.

**O mesmo produto em duas lojas era quase sempre do mesmo vendedor.** Panvel e Época tinham 14 produtos em comum à
venda, casados pelo código de barras. Em 12 deles, quem vendia no site da Panvel era a própria Época. Nos 12, o preço na
Panvel era igual, até o centavo, ao preço no cartão da Época, enquanto o site da Época cobrava 5% menos no PIX.

**Duas farmácias, muitas vezes um vendedor só, e mesmo assim dois preços.** A Drogaria São Paulo entrou mais tarde, em
23/12/2026, com 60 produtos escolhidos porque o endereço se parece com um da Panvel. Os 60 foram lidos, e 45 estavam à
venda nas duas lojas com o mesmo código de barras ([histórico das
leituras](https://github.com/Pauloh7/price-witness/blob/data/prices.sql)). Em 25 dos 45 o vendedor era a mesma empresa
nas duas lojas: 22 estavam mais baratos na Drogaria São Paulo, 3 custavam o mesmo e nenhum estava mais barato na Panvel.
Nos outros 20, metade tinha diferença maior que 16%. O mesmo vendedor pode estar escrito de dois jeitos, como "Kassio
Perfumaria" e "KASSIO PERFUMARIA", então os nomes são comparados sem maiúsculas nem acentos.

**Um produto tem dois preços.** O preço no cartão era maior que o do PIX em 20 das 24 ofertas em estoque da KaBuM!, e em
13 das 63 da Decathlon. Na Decathlon, o JSON-LD traz o preço no PIX e o estado da página traz o do cartão com o nome
`price`. Um monitor que pega um de cada loja compara coisas diferentes, por isso os dois são gravados.

**Produto esgotado tem uma cara em cada loja.** O JSON-LD do Carrefour informa preço 0. A meta tag da Época manteve o
preço de um tamanho que tinha acabado. A Dafiti deixa o texto "Produto Esgotado" escondido no HTML dos produtos que
estão à venda. A Panvel tira a oferta do JSON-LD ([página de teste](../tests/data/pages/panvel-sold-out.html)), ou a mantém
com preço e `OutOfStock` ([página de teste](../tests/data/pages/panvel-priced-sold-out.html), lida em 23/12/2026). A
Drogaria São Paulo mantém um preço de R$ 9.999.876,00 nos dados internos ([página de
teste](../tests/data/pages/drogariasp-sold-out.html)).

## Limites

- Uma leitura por dia: um preço que mudou e voltou entre duas leituras não é visto. O GitHub também pode atrasar ou
  pular uma rodada agendada.
- Os produtos acompanhados são uma amostra, não o catálogo das lojas, então a página não diz qual loja é mais barata no
  geral.
- Os preços são os de um visitante sem login e sem CEP informado. A Panvel usa um CEP padrão, de Porto Alegre. O frete
  não está incluído.
- Fora da Panvel, da Drogaria São Paulo, da Motorola e da Océane, o nome do vendedor vem de um lugar só da página.
- Lupo, Natura, Brastemp e Consul não dizem o vendedor no JSON-LD, então é gravada a própria loja. Na Brastemp e na
  Consul isso exige que o botão de compra traga o vendedor 1. Outro vendedor é gravado pelo código, como
  `seguroseservicoscns`, quando o estado da página o traz como o único com estoque, pelo mesmo preço. A página não diz o
  nome dele.
- Arezzo, Tok&Stok e Zona Sul não dizem o vendedor em lugar nenhum da página, então é gravada a própria loja. A Polishop
  também não diz, e é gravada quando o estado da página traz o vendedor 1.
- Nenhuma página esgotada foi encontrada na Renner nem na Zona Sul, então página sem o botão de compra é recusada. Na
  Renner, só é lido o tamanho com que a página abre.
- A Ultrafarma tem produtos com um preço para uma unidade e outro para várias. Eles são recusados, porque o preço no PIX
  exibido é o de várias.
- O estoque da Telhanorte é o mostrado a um visitante que não informou o CEP. Se ele muda com a região, não foi
  conferido.
- KaBuM!, Dafiti, Natura, Ultrafarma, Arezzo, Renner e Tok&Stok não publicam código de barras, então não são comparadas com outras lojas.
- Quando a KaBuM! oferece um pagamento único no cartão, a página mostra um terceiro preço; o preço no cartão fica vazio.
- A Dafiti serve dois layouts de página, e só um é lido; o outro sai como `layout_changed`. Numa rodada anterior, 11 dos
  18 endereços sorteados do sitemap dela responderam 404.
- Só o vendedor escolhido pela loja é gravado. Em 23/12/2026, 4 dos 96 produtos acompanhados vendidos por parceiros na
  Panvel listavam outro vendedor, com nome e sem preço (`sellers` nos dados internos). Nenhum dos 23 produtos da Época
  e 22 da Decathlon conferidos tinha dois vendedores com estoque.
- Dois produtos cujas páginas nunca puderam ser lidas, um da KaBuM! e um da Decathlon, foram trocados em 23/12/2026.
- Cinco dos remédios acompanhados saem como `in_store_only`, sem preço (conferido em 28/12/2026). Três são da
  Ultrafarma, que os marca como venda exclusiva da loja física e não tem botão de compra. Dois são da Panvel: os dados
  internos dizem `InStoreOnly`, mas a página mostra preço e botão de compra. Se esse botão leva a um pedido, não foi
  conferido.
- O `robots.txt` é respeitado, e loja cujo `robots.txt` não pode ser lido não é coletada.
