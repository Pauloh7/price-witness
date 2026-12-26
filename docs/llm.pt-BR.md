# Um modelo de linguagem poderia substituir os leitores?

*[Read in English](llm.md)* · Voltar ao [README](../README.pt-BR.md).

Os dois testados aqui, não. São modelos pequenos, que rodam num computador de casa, e leram o preço e o estoque de 106
páginas reais de produto. O melhor resultado foi de 97 certas e **9 erradas, sem nada na resposta que mostrasse isso**.
Uma regra simples, sem modelo, teve 84 certas e 4 erradas, e deixou 18 sem resposta.

Medido em 26/12/2026 com `qwen3:8b` e `llama3.1:8b`, no Ollama e numa RTX 3070. Todas as contagens abaixo vêm de
[llm-pages.csv](llm-pages.csv), que traz o endereço de cada página, a resposta certa e o que cada um respondeu.

## Resultado

| Quem leu a página | Certas | Não respondeu | Erradas |
|---|---|---|---|
| Regra simples: o JSON-LD da página, sem modelo | 84 | 18 | **4** |
| qwen3, só o texto visível | 83 | 8 | **15** |
| llama3.1, só o texto visível | 74 | 8 | **24** |
| qwen3, texto visível e JSON-LD | 97 | 0 | **9** |
| llama3.1, texto visível e JSON-LD | 94 | 4 | **8** |

JSON-LD são os dados do produto que as lojas põem na página para os buscadores. "Certa" quer dizer estoque e preço à
vista corretos, com até um centavo de diferença. "Não respondeu" é o resultado seguro: um preço que falta é percebido,
um preço errado é gravado.

## O que deu errado

- **Preço que não estava no texto.** O texto das quatro páginas da Renner não tem nenhum "R$", e mesmo assim os dois
  modelos deram um preço nas quatro. Para [um produto de 200 ml](https://www.lojasrenner.com.br/p/alfaparf-semi-di-lino-diamond-illuminating-mascara-capilar-200ml/-/A-7010706889289-br.lr)
  que custa 102,90, o llama3.1 respondeu 200,00.
- **Preço tirado das perguntas e respostas.** [Uma página da Motorola](https://www.motorola.com.br/kit-smartphone-motorola-moto-g86-512-gb-12-gb-ram-moto-buds-2-1/p)
  diz "custa cerca de R$2.249 à vista no PIX". O kit à venda ali custava R$ 2.398,50 no JSON-LD, e o llama3.1 respondeu
  2.249 mesmo recebendo os dois.
- **Preço do cartão no lugar do Pix.** Os 4 erros da regra simples são todos esse. Um exemplo é
  [este brinquedo](https://www.rihappy.com.br/brinquedo-educativo-seninha-minha-primeira-oficina-pakitoys/p): 168,99 no
  JSON-LD e 160,54 no Pix, na página. Com texto e JSON-LD, cada modelo repetiu 3 dos 4.
- **Tamanho esgotado listado como à venda.** Em 26 páginas com parte dos tamanhos esgotada, com texto e JSON-LD, o qwen3
  listou os tamanhos certos em 12 e o llama3.1 em 2. Eles incluíram um tamanho esgotado, ou algo que nem é tamanho, em 7
  e em 12.

Conferir se o preço existe na página pegaria 2 dos 9 erros do qwen3 com JSON-LD, e nenhum dos 8 do llama3.1.

## Onde um modelo ajudou

A regra ficou sem resposta em 18 páginas, de Dafiti, Época, Drogaria São Paulo e Panvel. Nas mesmas 18, com texto e
JSON-LD:

| | Certas | Não respondeu | Erradas |
|---|---|---|---|
| qwen3 | 15 | 0 | 3 |
| llama3.1 | 16 | 2 | 0 |

Nesta amostra, a regra primeiro e o llama3.1 só para o que sobra deu 100 certas, 2 sem resposta e 4 erradas. É o melhor
uso encontrado aqui, e 18 páginas são poucas para chamá-lo de seguro.

Com texto e JSON-LD, o tempo mediano por página foi de 3,3 segundos no qwen3 e 2,1 no llama3.1. Os leitores levaram 0,02
em média, num teste separado com 10 páginas completas no mesmo computador.

## Como foi medido

- **Páginas.** 112 produtos sorteados do histórico deste projeto, por tipo de caso: esgotado, parte dos tamanhos
  esgotada, todos os tamanhos à venda, vendido por parceiro, preço no Pix e no cartão, e preço único. Cada página foi
  baixada completa, com o próprio cliente do projeto.
- **Ficaram de fora.** Seis: três sem o JSON-LD que o leitor exige (duas da Motorola e uma da Océane), duas recusadas
  pela Lupo, e uma do Boticário com duas respostas válidas, porque aquela cor estava esgotada e outras não. Restam 106
  páginas de 22 lojas.
- **Respostas certas.** Vêm dos leitores, que só gravam um preço quando duas partes da página concordam. As 32 páginas
  em que um modelo ou a regra deu outra resposta foram conferidas de novo na página, e os leitores estavam certos em
  todas.
- **O que os modelos receberam.** O texto, sem o que o HTML marca como escondido, e o JSON-LD: 12 mil caracteres por
  página em média, contra 569 mil de HTML.
- **A pergunta.** Pede `null` quando a página não diz. Uma primeira rodada foi descartada: a pergunta trazia "1234.56"
  como exemplo de formato, e esse número, ou 123.45, voltou como preço 6 vezes.

## Limites

- Uma rodada para cada modelo e formato, com dois modelos pequenos. Nenhum modelo maior foi testado.
- Os leitores não recebem nota aqui, porque as respostas certas vêm deles. As páginas que eles não conseguiram ler
  ficaram de fora.
- Em 2 dos seus 9 erros, o qwen3 achou o preço e deixou de fora o ponto dos centavos: 11305 em vez de 113.05. A pergunta
  pedia "só dígitos e um ponto antes dos centavos", e nenhum outro texto foi testado.
- As páginas são das lojas e não estão no repositório. Preços mudam, então o mesmo endereço pode mostrar outro valor.
