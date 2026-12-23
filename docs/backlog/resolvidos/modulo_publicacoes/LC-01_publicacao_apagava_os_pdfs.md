# LC-01 · Publicar uma edição pela tela apagava os PDFs

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Publicar um ZIP pela tela terminava como concluído, mas os PDFs extraídos eram apagados no final. A busca funcionava e nenhum documento abria.

## Solução
O código antigo foi removido na etapa 10.6. Conferência no módulo novo:

A atualização não usa mais ZIP nem pasta temporária como destino. O manual novo é conferido numa pasta de preparo e só então **movido** para o acervo; o que sai fica guardado e pode voltar.

## Verificação
`tests/manuais/test_atualizacao.py`: atualizar e desfazer, queda no meio da troca e falha ao pôr o novo no lugar.
