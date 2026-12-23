# LC-69 · Data vazia ou sem fuso dava erro 500

> **Etapa:** 9 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-09-calendario`

## Problema
Criar, editar ou consultar eventos misturando data com e sem fuso dava erro 500. O mesmo acontecia ao editar enviando um campo obrigatório vazio.

## Solução
- Data sem fuso é a hora da unidade. Toda data de entrada é convertida para UTC (`entrada_em_utc`, em `app/shared/core/tempo.py`).
- Início, fim, militar e tipo não podem ser apagados na edição: `422`, "não pode ficar em branco". A observação pode.
- O nome do tipo de evento só com espaços é recusado.
- Evento de tipo ou militar desativado continua editável. Antes, o servidor recusava a edição, e o formulário vinha sem a opção.

## Verificação
`tests/test_calendario.py` e Chrome.
