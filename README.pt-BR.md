# price-witness

[![CI](https://github.com/Pauloh7/price-witness/actions/workflows/ci.yml/badge.svg)](https://github.com/Pauloh7/price-witness/actions/workflows/ci.yml)
[![Coleta diária](https://github.com/Pauloh7/price-witness/actions/workflows/daily.yml/badge.svg)](https://github.com/Pauloh7/price-witness/actions/workflows/daily.yml)

*[Read in English](README.md)*

Um monitor de preços que lê 23 lojas brasileiras todo dia e só registra um preço quando **duas partes da página
concordam**. Ele nunca confunde um bloqueio com produto esgotado.

**[Veja os preços de hoje](https://pauloh7.github.io/price-witness/)** (página em inglês)

[<picture><source media="(prefers-color-scheme: dark)" srcset="docs/map-dark.png"><img src="docs/map-light.png" alt="A página pública em 24/12/2026: 896 de 904 produtos lidos em 23 lojas, e um mapa de 38 lojas agrupadas pelo que cada uma respondeu"></picture>](https://pauloh7.github.io/price-witness/)

*A página em 24/12/2026.*

## Por que duas testemunhas

Um scraper que quebra fazendo barulho é fácil de consertar. O que sai caro é o que continua rodando e grava um número
errado: preço zero, o preço de outro tamanho, "esgotado" porque um seletor não achou nada.

Por isso cada leitor tira o preço e o estoque dos dados de dentro da página e confere com o que o comprador vê, ou com
uma segunda cópia dos dados. Quando discordam, nada é gravado. Toda página termina em um de oito vereditos, e
só o `ok` grava ofertas:

| Veredito | Significado |
|---|---|
| `ok` | Preço e estoque foram confirmados, e o vendedor é conhecido |
| `in_store_only` | A loja marca o produto como vendido só nas lojas físicas, então não há preço online |
| `layout_changed` | A página veio, mas as partes discordam ou falta algo esperado |
| `challenge` | Uma proteção contra robôs respondeu no lugar da loja, com um teste |
| `blocked` | O pedido foi recusado |
| `not_found`, `site_error`, `fetch_error` | 404 ou 410, outro erro HTTP, sem resposta |

## O que ele encontrou

- **Duas lojas, um vendedor só.** De 14 produtos à venda na Panvel e na Época, 12 eram vendidos pela Época nas duas. O
  site dela cobrava 5% menos no PIX.
- **Esgotado tem uma cara em cada loja.** Uma informa preço 0, outra um preço de R$ 9.999.876,00, e uma terceira deixa o
  texto "Produto Esgotado" escondido nas páginas dos produtos à venda.
- **Status 200 não prova que a página veio.** A Zara respondeu um desafio com ele.

Os achados são de 23/12/2026. [O que cada loja mostrou](docs/stores.pt-BR.md) traz os resultados loja a loja e os
limites conhecidos.

## Como os leitores são testados

Página salva só prova que o leitor funcionou no dia em que ela foi salva. Então um teste pega 69 páginas reais e as
estraga, um elemento, um preço ou um valor de cada vez: 45.367 variações, geradas pelo próprio teste. Cada uma tem de ser
recusada ou lida exatamente como antes. Duas não são, as duas pela mesma lacuna conhecida, e nenhum preço é afetado.

## Todo dia

Uma rodada no GitHub Actions lê 904 produtos, guarda o histórico como texto no branch
[`data`](https://github.com/Pauloh7/price-witness/tree/data) e publica a página. Quando uma loja lê menos de 80% dos
produtos, a rodada termina em vermelho e abre uma issue sobre ela, fechada no próximo dia em que a loja for lida de novo.
Não há servidor nem serviço pago.

Ele respeita o `robots.txt`, espera pelo menos 3 segundos entre os pedidos a uma loja e identifica as proteções contra robôs sem
contorná-las.

## Como rodar

Python 3.12 ou mais novo.

```bash
pip install -e ".[dev]"

price-witness track kabum dafiti --count 20      # acompanha produtos sorteados dos sitemaps
price-witness collect                            # lê todos uma vez
price-witness report                             # últimos resultados, e o mesmo produto entre lojas
price-witness page site                          # grava a página pública em site/index.html
```

`price-witness --help` lista os outros comandos.

## Mais

- [Como funciona](docs/how-it-works.pt-BR.md): o teste de páginas estragadas, a coleta diária, o código de barras e como
  incluir uma loja
- [O que cada loja mostrou](docs/stores.pt-BR.md): resultados loja a loja, lojas que ficaram de fora e limites
- [Quem respondeu: a loja ou a proteção contra robôs?](docs/protections.pt-BR.md): 15 lojas e o que voltou
- [Um modelo de linguagem poderia substituir os leitores?](docs/llm.pt-BR.md): dois modelos pequenos em 106
  páginas reais, e onde eles erraram
- [Um modelo de linguagem consegue consertar um leitor?](docs/repairs.pt-BR.md): 88 consertos de três modelos, e
  quais gravaram dado errado

## Licença

MIT
