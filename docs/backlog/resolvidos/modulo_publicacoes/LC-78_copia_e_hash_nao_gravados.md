# LC-78 · Cópia e hash da edição nunca eram gravados

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Os campos da cópia e do hash ficavam sempre vazios, e excluir a edição não apagava a cópia.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

Não há mais edições. Cada PDF é conferido com o MD5 declarado pela Embraer, e cada revisão guardada pode ser apagada pela tela. A cópia no R2 é um arquivo por manual, com o registro do que já foi enviado.

## Verificação
`test_md5_errado_nao_entra_e_os_outros_entram`, `test_apagar_uma_revisao_guardada` e `tests/manuais/test_copia_r2.py` (R2 simulado). No R2 real, em 23/12/2026: 52 pacotes enviados e baixados, com os 12.727 arquivos idênticos.
