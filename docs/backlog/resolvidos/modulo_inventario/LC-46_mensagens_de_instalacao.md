# LC-46 · Instalação sem conferir P/N e com mensagem errada

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
A instalação aceitava um item de P/N diferente do da posição e posição inativa. Qualquer erro de gravação aparecia como "conflito de slot" ou "S/N já cadastrado", mesmo quando faltava a aeronave ou o equipamento.

## Solução
- A instalação confere se o P/N é compatível, pela mesma regra do LC-04, e se a posição está ativa.
- Uma posição inativa ainda pode ser esvaziada.
- Item, posição, aeronave ou P/N inexistente tem mensagem própria.
- O aviso de repetição só aparece quando há mesmo uma repetição.
- O aviso de item já instalado diz também em qual posição ele está.

## Verificação
`tests/unit/test_inventario_regras.py`.
