# Botão "Exportar" nas telas

> **Status:** ideia futura, sem data · **Origem:** pedido do responsável em 22/12/2026, na validação da etapa 6

## Situação
O sistema já exporta panes em planilha, mas só pelo endereço. Nenhuma tela tem botão para isso.

| Dados | Endereço |
|---|---|
| Panes | `/panes/export?format=xlsx` |
| Inventário | `/equipamentos/inventario/export` |
| Inspeções | `/inspecoes/export` |
| Pedidos | `/pedidos/export` |

Em Panes, `format=csv` gera CSV no lugar de XLSX.

## Proposta
- Botão **Exportar** na tela de Panes, que baixa a planilha com os mesmos filtros da lista.
- Se for útil, repetir nas outras três telas.

## Cuidados
- A exportação de panes para em 1.000 registros e só avisa por um cabeçalho da resposta (`X-Export-Truncated`). O botão precisa mostrar esse aviso.
- A de panes não tem filtro para as excluídas.
- Seguir a [CSP](../../methodology/CSP.md): sem script nem evento dentro do HTML.
