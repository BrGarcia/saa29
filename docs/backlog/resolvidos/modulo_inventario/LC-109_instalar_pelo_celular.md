# LC-109 · Instalar equipamento pelo celular

> **Etapa:** 13 · **Corrigido em:** 28/12/2026 · **Branch:** `fix/etapa-13-mobile` · **Validação do responsável:** 28/12/2026

## Problema
A tela só oferecia itens com status `ESTOQUE`, que instalar e remover nunca gravam. A lista ficava sempre vazia.

## Solução
Em estoque é todo item sem instalação ativa, menos os baixados (`REMOVIDO`). A API ganhou o filtro `em_estoque` em `GET /equipamentos/itens/`. Opção recomendada no roadmap, confirmada pelo responsável em 28/12/2026.

A escolha em lista deu lugar ao S/N digitado, com esses itens como sugestão ([LC-121](LC-121_trocar_sn_pelo_celular.md)).

## Verificação
No Chrome, em tamanho de celular: `test_lc109_remove_e_instala_o_mesmo_item` e `test_em_estoque_e_o_item_sem_instalacao_ativa`. Falta conferir em um aparelho.
