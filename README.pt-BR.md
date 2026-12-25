# price-witness

*[Read in English](README.md)*

Um monitor de preços que lê 23 lojas brasileiras e só registra um preço quando **duas partes da página concordam**. Ele
nunca confunde um bloqueio com produto esgotado.

**[Veja os preços de hoje](https://pauloh7.github.io/price-witness/)**: uma página, em inglês, refeita todo dia com o
histórico coletado.

Um scraper que quebra fazendo barulho é fácil de consertar. O que sai caro é o que continua rodando e grava um número
errado: preço zero, o preço de outro tamanho, "esgotado" porque um seletor não achou nada. Aqui toda página termina em
um de sete vereditos, e só o `ok` grava ofertas:

| Veredito | Significado |
|---|---|
| `ok` | Preço, estoque e vendedor foram lidos e confirmados |
| `layout_changed` | A página veio, mas as partes discordam ou falta algo esperado |
| `challenge` | Uma proteção contra robôs respondeu no lugar da loja, com um teste |
| `blocked` | O pedido foi recusado |
| `not_found`, `site_error`, `fetch_error` | 404 ou 410, outro erro HTTP, sem resposta |

## O que ele encontrou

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
[`jsonld.py`](price_witness/stores/jsonld.py), e o [`shops.py`](price_witness/stores/shops.py) diz onde cada página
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
[`states.py`](price_witness/stores/states.py): a segunda testemunha delas é o estado a partir do qual a página é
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
estão à venda. A Panvel tira a oferta do JSON-LD ([página de teste](tests/data/pages/panvel-sold-out.html)), ou a mantém
com preço e `OutOfStock` ([página de teste](tests/data/pages/panvel-priced-sold-out.html), lida em 23/12/2026). A
Drogaria São Paulo mantém um preço de R$ 9.999.876,00 nos dados internos ([página de
teste](tests/data/pages/drogariasp-sold-out.html)).

## Quem respondeu: a loja ou a proteção contra robôs?

O código de status não basta. Isto é o que 15 lojas responderam a um cliente HTTP simples em 23/12/2026:

| O que voltou | Tipo de desafio | Lojas |
|---|---|---|
| Desafio da DataDome (403) | captcha | Etsy, Leroy Merlin |
| Desafio da HUMAN, antiga PerimeterX (429) | captcha | Wayfair |
| Desafio da Kasada (429) | prova de JS | Chewy |
| Desafio da Cloudflare (403) | prova de JS | Carrefour, StockX, Terabyte |
| Desafio da Akamai **com status 200** | redirecionamento | Zara |
| Recusa atribuída à Akamai (403) | | Adidas, Magazine Luiza, Nike |
| Recusa, proteção não identificada (403) | | Pichau |
| Página normal, proteção presente | | Walmart (HUMAN e Akamai), Casas Bahia, Netshoes (Akamai) |

**A mesma loja pode responder diferente de uma visita para outra.** Em 23/12/2026 o mesmo cliente visitou as 15 lojas
duas vezes a partir de servidores do GitHub, às [21:24
UTC](https://github.com/Pauloh7/price-witness/actions/runs/51441466683) e às [21:40
UTC](https://github.com/Pauloh7/price-witness/actions/runs/51443606998); cada link tem o log com as 15 respostas. Três
foram diferentes. Terabyte: 200, depois um desafio da Cloudflare. Wayfair: um desafio da PerimeterX, depois 200. Pichau:
um desafio da Cloudflare, depois um 403 sem nenhuma proteção conhecida. O motivo não foi apurado. [A
página](https://pauloh7.github.io/price-witness/) mostra uma visita por dia e o que mudou desde a visita anterior. À
loja que recusa o `robots.txt` não se pede mais nada.

A página começa com um mapa de todas as lojas: as 23 com preços lidos e as 15 dessas visitas. Cada uma fica no grupo do
seu último resultado: preços lidos, página inicial aberta, desafio, recusa ou sem resultado.

O `diagnose.py` separa dois fatos: a proteção está *presente* quando o cookie ou script dela vem numa página normal, e
*agiu* quando a página é dela. Três tipos de desafio são separados: o **captcha**, que exige um humano para resolver, a
**prova de JS**, que roda sozinha e grava um cookie se o navegador passar, e o **redirecionamento** que leva um token de
validação. Dez dessas respostas, reduzidas, estão nos testes.

O projeto identifica as proteções, não as contorna. Uma loja que recusa duas vezes seguidas é deixada em paz até a
próxima rodada. É por isso que o Carrefour, cujo leitor funciona nas páginas salvas, não está nos resultados: ele
responde a este cliente com um desafio.

## Os leitores percebem mesmo?

Página fixa em teste só prova que o leitor funciona no dia em que ela foi salva. Então o `tests/test_mutations.py` pega
69 páginas reais e as estraga, um elemento, um valor ou um campo do JSON de cada vez:

- 47.302 páginas estragadas
- 9.824 recusadas, e as outras lidas exatamente como antes
- 2 erros silenciosos, os dois da mesma lacuna: a Dafiti mostra o tamanho esgotado num lugar só e, sem ele, o tamanho
  some do resultado. Nenhum preço é afetado

Esse teste achou erros reais enquanto os leitores eram escritos: vendedor ausente lido como "esgotado", e um preço no
cartão que vinha de um lugar só.

## Todo dia

O [`daily.yml`](.github/workflows/daily.yml) lê cada produto acompanhado e visita as 15 lojas do radar uma vez por dia
num servidor do GitHub, guarda o histórico como texto SQL no branch
[`data`](https://github.com/Pauloh7/price-witness/tree/data) e publica a página. Toda leitura é guardada, mas as ofertas
dela só são gravadas quando algo nelas mudou; as visões `readings` e `offers` devolvem cada leitura inteira. A rodada
termina em vermelho quando uma loja lê menos de 80% dos produtos, e o que foi lido é guardado e publicado mesmo assim.
Ela também abre uma issue, uma por vez. Até três páginas por loja que não puderam ser lidas ficam anexadas à rodada por
14 dias (`failed-pages`), com o endereço e o motivo. Todo número e toda frase sobre os preços na página são calculados
do histórico, inclusive o título.

A página desenha os seis preços que mais variaram nos últimos 90 dias, a partir de R$ 0 e sem JavaScript. Dia sem preço,
esgotado ou não lido, é um corte na linha: nada é desenhado sem ter sido lido.

## Uso

Python 3.12 ou mais novo.

```bash
pip install -e ".[dev]"

price-witness track kabum dafiti --count 20      # produtos sorteados dos sitemaps
price-witness pairs panvel drogariasp --count 30 # produtos que parecem iguais em duas lojas
price-witness collect                            # lê todos uma vez; rode de novo para formar o histórico
price-witness collect --keep-failed failed       # e guarda até 3 páginas por loja que não puderam ser lidas
price-witness report
price-witness radar                              # vê qual proteção responde em 15 lojas
price-witness page site                          # grava a página pública em site/index.html
```

```
14 products on sale in more than one store, by barcode; 12 from the same seller in all

00079625019940  Real Techniques Kit - 2 Esponjas para Pó Kit
    R$    113.05  epoca      sold by Época Cosméticos, R$ 119.00 by card
    R$    119.00  panvel     sold by Época Cosméticos
```

O `pairs` usa as palavras do endereço só para escolher o que ler. Quem decide se as duas páginas são do mesmo produto é
o código de barras, com o dígito verificador conferido; códigos que a loja criou para uso interno são ignorados.

Para incluir uma loja que tem JSON-LD, descreva-a em `stores/shops.py`. Se o preço só aparece depois que o JavaScript roda, use o `stores/states.py`. Para as outras, escreva um
`read(html) -> list[Offer]` com as funções de `stores/base.py`. Depois coloque-a em `STORES` e salve uma página com o `scripts/slim.py`. O teste de páginas estragadas passa a cobri-la sem código novo.

## Limites

- Uma leitura por dia: um preço que mudou e voltou entre duas leituras não é visto. O GitHub também pode atrasar ou
  pular uma rodada agendada.
- Os produtos acompanhados são uma amostra, não o catálogo das lojas, então a página não diz qual loja é mais barata no
  geral.
- Os preços são os de um visitante sem login e sem CEP informado. A Panvel usa um CEP padrão, de Porto Alegre. O frete
  não está incluído.
- Fora da Panvel, da Drogaria São Paulo, da Motorola e da Océane, o nome do vendedor vem de um lugar só da página.
- Lupo, Natura, Brastemp e Consul não dizem o vendedor no JSON-LD, então é gravada a própria loja. Na Brastemp e na
  Consul isso exige que o botão de compra traga o vendedor 1.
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
- Dois remédios controlados da Panvel saem como `layout_changed`: os dados internos dizem `InStoreOnly`, mas a página
  mostra preço e botão de compra. A página não diz qual está certo, então nada é gravado.
- Oito lojas têm leitor, mas não podem ser acompanhadas: Terabyte, Pichau, Magazine Luiza, Nike, Zara, Adidas, Etsy e
  StockX, marcadas com `collected=False` em [`stores/__init__.py`](price_witness/stores/__init__.py) e fora das opções
  do `track` e do `pairs` em [`cli.py`](price_witness/cli.py). As 15 páginas de teste delas estão em
  [`tests/data/built`](tests/data/built), escritas à mão, como anotado no [`conftest.py`](tests/conftest.py). As 69
  páginas reais acima são as de [`tests/data/pages`](tests/data/pages).
- O [`browser.py`](price_witness/browser.py) é um experimento: nenhum outro módulo o importa (busca no repositório em
  23/12/2026).
- O `robots.txt` é respeitado, e loja cujo `robots.txt` não pode ser lido não é coletada.

## Licença

MIT
