# Como funciona

*[Read in English](how-it-works.md)* · Voltar ao [README](../README.pt-BR.md).

## Os leitores percebem mesmo?

Página fixa em teste só prova que o leitor funciona no dia em que ela foi salva. Então o `tests/test_mutations.py` pega
69 páginas reais e as estraga, um elemento, um valor ou um campo do JSON de cada vez:

- 45.367 páginas estragadas, todas geradas pelo próprio teste a partir dessas 69: nenhuma é escrita à mão nem fica no
  repositório
- 8.993 recusadas, e as outras lidas exatamente como antes
- 2 erros silenciosos, os dois da mesma lacuna: a Dafiti mostra o tamanho esgotado num lugar só e, sem ele, o tamanho
  some do resultado. Nenhum preço é afetado

Esse teste achou erros reais enquanto os leitores eram escritos: vendedor ausente lido como "esgotado", e um preço no
cartão que vinha de um lugar só.

## Todo dia

O [`daily.yml`](../.github/workflows/daily.yml) lê cada produto acompanhado e visita as 15 lojas do radar uma vez por dia
num servidor do GitHub, guarda o histórico como texto SQL no branch
[`data`](https://github.com/Pauloh7/price-witness/tree/data) e publica a página. Toda leitura é guardada, mas as ofertas
dela só são gravadas quando algo nelas mudou; as visões `readings` e `offers` devolvem cada leitura inteira. A rodada
termina em vermelho quando uma loja lê menos de 80% dos produtos, e o que foi lido é guardado e publicado mesmo assim.
Ela também abre uma issue, uma por vez. Até três páginas por loja que não puderam ser lidas ficam anexadas à rodada por
14 dias (`failed-pages`), com o endereço e o motivo. Todo número e toda frase sobre os preços na página são calculados
do histórico, inclusive o título.

A página desenha os seis preços que mais variaram nos últimos 90 dias, a partir de R$ 0 e sem JavaScript. Dia sem preço,
esgotado ou não lido, é um corte na linha: nada é desenhado sem ter sido lido.

## Todos os comandos

```bash
price-witness track kabum dafiti --count 20      # produtos sorteados dos sitemaps
price-witness pairs panvel drogariasp --count 30 # produtos que parecem iguais em duas lojas
price-witness collect                            # lê todos uma vez; rode de novo para formar o histórico
price-witness collect --keep-failed failed       # e guarda até 3 páginas por loja que não puderam ser lidas
price-witness report
price-witness radar                              # vê qual proteção responde em 15 lojas
price-witness page site                          # grava a página pública em site/index.html
```

## O mesmo produto, pelo código de barras

```
14 products on sale in more than one store, by barcode; 12 from the same seller in all

00079625019940  Real Techniques Kit - 2 Esponjas para Pó Kit
    R$    113.05  epoca      sold by Época Cosméticos, R$ 119.00 by card
    R$    119.00  panvel     sold by Época Cosméticos
```

O `pairs` usa as palavras do endereço só para escolher o que ler. Quem decide se as duas páginas são do mesmo produto é
o código de barras, com o dígito verificador conferido; códigos que a loja criou para uso interno são ignorados.

## Incluir uma loja

Para incluir uma loja que tem JSON-LD, descreva-a em `stores/shops.py`. Se o preço só aparece depois que o JavaScript
roda, use o `stores/states.py`. Para as outras, escreva um `read(html) -> list[Offer]` com as funções de
`stores/base.py`. Depois coloque-a em `STORES` e salve uma página com o `scripts/slim.py`. O teste de páginas estragadas
passa a cobri-la sem código novo.
