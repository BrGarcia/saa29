# LC-26 · Partes do envio local gravadas sem validação

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
No modo local, o código do envio virava nome de pasta sem validação, a lista de partes era ignorada e cada parte ia inteira para a memória.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

O envio em partes do módulo antigo saiu de `storage.py`. No novo, o código tem formato fixo, só entram os arquivos da lista aprovada e cada pedido leva até 16 MB.

## Verificação
`test_pedacos_fora_do_lugar_sao_recusados`, `test_concluir_antes_de_chegar_tudo_e_recusado` e `tests/manuais/test_origem.py` (caminhos perigosos).
