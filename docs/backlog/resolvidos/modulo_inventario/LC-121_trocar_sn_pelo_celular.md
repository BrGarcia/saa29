# LC-121 · Instalar e trocar pelo S/N no celular

> **Etapa:** 13 · **Feito em:** 28/12/2026 · **Branch:** `fix/etapa-13-mobile` · **Validação do responsável:** 28/12/2026

## Problema
Na aba Inventário do celular, a posição ocupada só tinha "Remover". A posição vazia só aceitava S/N já cadastrado. Como o banco será preenchido aos poucos, o mantenedor não conseguia registrar na linha o que acabou de instalar.

## Solução
- A posição ocupada ganhou **Trocar**, ao lado de Remover. A vazia segue com **Instalar**. As duas pedem o S/N da plaqueta.
- Os S/N daquele P/N que não estão em nenhuma aeronave aparecem como sugestão.
- A gravação é a do ajuste de inventário do computador (`POST /equipamentos/inventario/ajuste`): sai o antigo e entra o novo de uma vez.
- O item que sai fica desinstalado, sem marca de defeito.

| Situação | O que a tela faz |
|---|---|
| S/N não cadastrado | Pede para conferir a plaqueta antes de cadastrar |
| P/N com controle de vencimento | Avisa que o S/N novo entra como vencido até lançarem a última execução |
| S/N instalado em outra posição ou aeronave | Diz onde está. Só tira de lá com confirmação, e a origem fica vazia |
| Sem sinal | Diz que não foi salvo e mantém o S/N digitado |

## Fora desta versão
Marcar item com defeito e ver o [histórico dos itens recolhidos](../../Melhorias%20Futuras/historico_itens_recolhidos.md).

## Verificação
No Chrome, em tamanho de celular: os testes `test_lc121_*`. Falta conferir em um aparelho.
