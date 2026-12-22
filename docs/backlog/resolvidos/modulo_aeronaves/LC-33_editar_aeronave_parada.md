# LC-33 · Editar aeronave estocada ou inativa dava erro

> **Etapa:** 3 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-03-aeronaves`

## Problema
A lista de situações do formulário não tinha `ESTOCADA` nem `INATIVA`. O campo ficava vazio e a API recusava a edição com 422.

## Solução
O formulário mostra a situação real e só a envia se ela for alterada. Em `INSPEÇÃO` e `INATIVA` o campo fica travado, com a indicação de onde mudar.

## Verificação
`tests/unit/test_situacao_aeronave.py`; edição de aeronave estocada, inativa e em inspeção no Chrome.
