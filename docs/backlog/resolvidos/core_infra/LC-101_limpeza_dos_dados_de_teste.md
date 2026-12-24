# LC-101 · Limpeza dos dados de teste apagava demais

> **Etapa:** 11 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-11-limpeza`

## Problema
`limpar_dados_producao.py` apagava também o catálogo e os modelos de inspeção, passava aeronave estocada para disponível, deixava no disco os arquivos dos anexos e não pedia confirmação.

## Solução
O script foi reescrito, para limpar os testes antes de o sistema entrar em uso:

- Mostra o que vai sair e só continua se for digitado `LIMPAR`.
- Faz antes uma cópia do banco, ao lado dele, com `_pre_limpeza` no nome.
- Apaga só panes, inspeções, os anexos delas e a ciência dada a elas.
- Muda a situação só da aeronave em inspeção ou com pane aberta, pela regra RN-15. A estocada continua estocada.

O nome do arquivo não mudou.

## Verificação
`tests/architecture/test_banco_novo.py::test_recriar_repetir_a_carga_e_limpar`. **Não foi executado no banco em uso.**
