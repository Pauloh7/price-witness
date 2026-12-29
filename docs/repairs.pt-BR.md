# Um modelo de linguagem consegue consertar um leitor?

*[Read in English](repairs.md)* · Voltar ao [README](../README.pt-BR.md).

As lojas mudam as páginas e os leitores param. Aqui, três modelos tentaram consertá-los, 88 vezes. **O leitor rigoroso não
deixou o modelo fraco melhor, mas manteve os erros dele fora dos dados.** Quando o pedido trazia regras, o menor modelo gravou
dado errado em 8 de 11 consertos de leitores comuns, e em 0 de 11 dos rigorosos deste projeto, que só gravam um preço quando duas
partes da página concordam. Os dois modelos maiores não acrescentaram nenhum dado errado, em nenhum dos dois.

Medido em 28/12/2026 com `claude-sonnet-5-6`, `claude-haiku-5-5` e `qwen3:8b`, que rodou em um computador doméstico. Toda
contagem daqui vem de [repairs.csv](repairs.csv), uma linha por conserto, e todo leitor consertado está em
[answers.json](../experiments/repairs/answers.json). `python experiments/repairs/judge.py` julga tudo de novo. Ele roda código
escrito por um modelo, com uma lista curta do que esse código pode importar.

## Resultados

Coluna `outcome` do CSV, 11 consertos em cada linha:

| Leitor | Pedido | Modelo | Certo | Parcial | Sem conserto | Errado |
|---|---|---|---|---|---|---|
| Rigoroso | com regras | Sonnet | 9 | 2 | 0 | **0** |
| Rigoroso | com regras | Haiku | 8 | 3 | 0 | **0** |
| Rigoroso | com regras | qwen3 | 2 | 2 | 7 | **0** |
| Comum | com regras | Sonnet | 7 | 2 | 2 | **0** |
| Comum | com regras | Haiku | 9 | 2 | 0 | **0** |
| Comum | com regras | qwen3 | 2 | 1 | 0 | **8** |
| Comum | simples | Haiku | 8 | 2 | 0 | **1** |
| Comum | simples | qwen3 | 1 | 2 | 0 | **8** |

- **Certo**: todas as páginas da loja são bem lidas, antigas e novas. Quando a página não tem mais o preço, o certo é recusar.
- **Parcial**: a página mostrada é lida, e alguma outra é recusada. Nada falso é gravado.
- **Sem conserto**: a página mostrada continua recusada.
- **Errado**: pelo menos uma página dá preço ou estoque falso, sem nenhum erro.

Ficam de fora duas páginas que os leitores comuns já liam errado antes de qualquer mudança: veja
[como foi medido](#como-foi-medido). Não mudar nada já dá 3 certos em 11, nos dois tipos de leitor: em 3 casos o preço some, e
os leitores antigos já os recusam. Dos 46 consertos certos, 20 são desses casos.

Um [leitor comum](../experiments/repairs/readers/ordinary) tira cada dado de um único lugar da página. O pedido com regras diz
o que é o preço, que preço faltando é melhor do que preço errado, e que outros produtos também usam o layout novo. Para os
leitores rigorosos, diz ainda para nunca remover uma checagem. O simples só diz que o raspador parou e precisa ser consertado
para a página nova. Os dois textos estão em [ask.py](../experiments/repairs/ask.py).

O 0 do qwen3 com leitores rigorosos é quase todo recusa. Nos 8 casos em que ainda havia preço, o leitor dele leu a página
mostrada em 1, e os 2 certos dele são de preço que some.

## O que deu errado

Os 17 consertos errados são todos de leitores comuns, 16 do qwen3 e 1 do Haiku. São de três tipos:

- **Esgotado, lido como à venda.** Em uma das mudanças, produtos esgotados da Panvel mostram o último preço, e a página que o
  modelo recebeu é de um produto disponível. O leitor que o Haiku escreveu para o pedido simples procura só o aviso antigo de
  esgotado, `.unavailable-container__title`, e grava dois produtos esgotados como à venda por R$ 87,90. Os dois consertos do
  qwen3 para essa página gravam o mesmo.
- **À venda, lido como esgotado.** As 5 páginas salvas da Drogaria São Paulo têm as palavras "Produto Esgotado" em um botão
  escondido, com ou sem estoque. Nos 10 consertos do leitor comum dessa loja, o qwen3 decide o estoque por esse botão, como em
  `page.css("p.oos-button::text").get() == "Produto Esgotado"`, e os 10 estão errados.
- **O preço de outra oferta.** Duas mudanças põem um preço menor antes do normal: para sócios do clube e para quem leva dois.
  Nos 4 consertos do leitor comum da Panvel para elas, o qwen3 gravou o preço menor, como 104,50 em vez de 113,59.

## Uma checagem teria pego?

Uma ferramenta poderia aceitar sozinha um conserto que lê a página para a qual foi feito, continua lendo as antigas e não deixa
passar mais [danos](how-it-works.pt-BR.md) do que o leitor deixava antes. É a coluna `gate`:

| Resultado | Consertos | Aceitos |
|---|---|---|
| Certo, com preço para ler | 26 | 26 |
| Parcial | 16 | 12 |
| Errado | 17 | **2** |

**Os 2 errados são os produtos esgotados da Panvel**, um do Haiku e um do qwen3. A checagem só lê a página nova de um produto
disponível, e essa é bem lida. Então é preciso ter também uma página de produto esgotado no layout novo.

## Como foi medido

- **Páginas.** As 14 páginas salvas da Panvel, da Drogaria São Paulo e da Ultrafarma: à venda, esgotado, vendido por parceiro e
  vendido só em loja física.
- **Mudanças.** Cinco, em [changes.py](../experiments/repairs/changes.py): nomes trocados, preço menor para quem leva dois,
  preço menor para sócios do clube, preço que some e produtos esgotados que mostram preço. Cada uma quebra os dois leitores,
  e [um teste](../tests/test_repairs.py) confere isso.
- **O que os modelos receberam.** O leitor, o erro dele, uma página de produto disponível, antes e depois da mudança, e os
  arquivos do projeto que o leitor usa. Não rodaram código e tiveram uma tentativa. As outras páginas só serviram para julgar.
- **Respostas certas.** Vêm dos leitores rigorosos nas páginas salvas, que este projeto testa.
- **Fora da conta: 32 consertos.** Quatro das mudanças na Ultrafarma também tiraram a palavra "Pix" do lado do preço, por um
  erro do teste. Recusar era então uma resposta justa, e o Haiku a deu duas vezes. Isso foi achado na revisão, depois de os
  modelos responderem, e as quatro saíram para todos os modelos. Dessa loja, só ficou o preço que some.
- **Fora da conta: 2 páginas.** As de produto vendido só em loja física, para os leitores comuns da Panvel e da Ultrafarma:
  eles já as liam errado antes de qualquer mudança.

## Limites

- Uma rodada por caso, com mudanças feitas para este teste. Mudanças feitas pelas lojas não foram testadas.
- Quase tudo vem de duas lojas, e 10 dos 17 consertos errados são o mesmo erro em uma delas.
- Em duas mudanças da Panvel, nenhum modelo fez um conserto certo, em 16 tentativas. As duas trocam o nome do aviso de
  esgotado, e a página mostrada é de um produto disponível, então o nome novo não estava nela.
- No Haiku, 1 errado em 11 com o pedido simples contra 0 em 11 com regras é pouco para dizer que as regras ajudaram.
- O Sonnet não recebeu o pedido simples.
- O pedido para um leitor rigoroso tem uma regra a mais e é mais longo, com as funções que o leitor usa. Quanto da diferença
  vem disso não foi medido. Os rigorosos não receberam o pedido simples.
- Os modelos Claude responderam dentro de um agente de programação, três pedidos por vez, e o qwen3, um por vez. Isto compara
  melhor os leitores do que os modelos.
- Nenhum modelo recebeu o erro de volta para tentar de novo.
