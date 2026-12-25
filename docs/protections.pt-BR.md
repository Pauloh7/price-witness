# Quem respondeu: a loja ou a proteção contra robôs?

*[Read in English](protections.md)* · Voltar ao [README](../README.pt-BR.md).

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
