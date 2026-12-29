# Histórico de instalações por S/N

> **Status:** dados prontos, tela por fazer · **Origem:** pedido do responsável em 29/12/2026

## 1. Objetivo

Consultar, no futuro, em quais aeronaves um S/N foi instalado e removido em um período. A tela pode esperar. Os dados que ela vai mostrar, não: o que não for guardado desde o começo não se recupera.

## 2. O que já é guardado

A tabela `instalacoes` tem, para cada passagem do item: aeronave, posição, data de entrada, data de saída, momento do registro e militar que registrou cada uma. A troca encerra o registro antigo e não o apaga. Item já instalado não pode ser excluído do cadastro.

Conferido em 29/12/2026, em uma cópia do banco de teste: um S/N transferido entre duas aeronaves teve as três passagens listadas por período.

## 3. O que faltava, e a decisão de 29/12/2026

1. **Consulta por S/N e período.** A tela Inventário mostra só as 15 últimas movimentações, sem busca. **Fica para o futuro.**
2. **Data real do serviço.** As telas gravam a data do registro. **Decisão:** continua assim. Se o serviço foi em outro dia, o encarregado escreve na observação.
3. **Troca real ou correção.** Corrigir um S/N digitado errado aparecia como troca de peça. **Decisão:** motivo opcional na Ciência de Alterações, com "Correção de S/N" entre as opções.

O mantenedor não informa nada além do S/N. O encarregado também não é obrigado: o que ficar em branco aparecerá como "motivo não informado".

Feito em [Motivo e observação na Ciência](../resolvidos/modulo_encarregado/motivo_e_observacao.md).

## 4. Para a tela futura

- Filtros: S/N e período. Colunas: aeronave, posição, entrada, saída, militares, motivo e observação.
- O motivo fica em `encarregado_ciencias`, ligado a `instalacoes` por `registro_id`. O da saída está no evento `REMOCAO`.
- "Retirada temporária" sem a peça ter voltado permite listar as posições à espera, com o S/N e há quantos dias.

## 5. Cuidado antes do uso real

Os 726 S/N do banco de desenvolvimento são provisórios (`SN-CHVC-5902`). Trocá-los pelos reais, um a um, criaria remoções de peças que nunca existiram. O certo é carregar os S/N reais em uma base limpa.

Relacionado: [histórico dos itens recolhidos](historico_itens_recolhidos.md).
