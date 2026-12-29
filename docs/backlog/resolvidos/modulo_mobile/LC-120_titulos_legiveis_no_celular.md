# LC-120 · Títulos quase invisíveis no celular

> **Etapa:** 13 · **Corrigido em:** 29/12/2026 · **Branch:** `fix/lc-120-titulos-do-celular` · **Validação do responsável:** pendente

## Problema
As telas do celular são sempre escuras, mas obedeciam ao tema guardado para o computador. No tema claro, que é o padrão, os títulos e as etiquetas de oficina saíam em cor escura sobre fundo escuro. Quem usava o tema escuro não via o defeito.

## Solução
As telas `/m/` ficam fixas no tema escuro (`data-tema-fixo`, em `mobile/base_mobile.html`). A preferência do computador não muda. Vale também para telas novas, sem acertar cor por cor.

| Texto | Contraste antes | Depois | Mínimo recomendado |
|---|--:|--:|--:|
| "Aeronaves na Linha de Voo" e "Nova Pane" | 1,3 | mais de 4,5 | 4,5 |
| Etiqueta ELE | 2,5 | mais de 4,5 | 4,5 |
| Etiqueta ELT | 3,1 | mais de 4,5 | 4,5 |

## Verificação
Contraste medido em 12 situações das telas `/m/`, nos dois temas. No Chrome, `test_lc120_titulos_e_etiquetas_legiveis`, que falha sem a correção. O que sobrou, sem relação com o tema, virou o LC-125.
