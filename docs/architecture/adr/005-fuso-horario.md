# ADR-005: Fuso horário único

**Data:** 22/12/2026 · **Status:** aceito

## Contexto

O sistema grava datas em UTC, mas vários cálculos de "hoje", "este mês" e "este ano" também usavam UTC ou o relógio do servidor. Depois das 21h de Brasília, isso já é o dia seguinte. A revisão de agosto de 2026 adiou a correção até existir um padrão único.

## Decisão

1. **Gravar em UTC.** Nada muda nas colunas nem nos dados existentes.
2. **Decidir e exibir no fuso da unidade**, definido em `APP_TIMEZONE` (padrão `America/Sao_Paulo`). Unidades em outro fuso, como `America/Porto_Velho`, só mudam essa variável.
3. **No servidor**, usar `app/shared/core/tempo.py`: `agora_utc()`, `hoje_local()`, `para_local()`, `inicio_do_dia_utc()` e `inicio_do_mes_utc()`. Não usar `date.today()` nem `datetime.now()` sem fuso em regra de negócio.
4. **No navegador**, usar `hojeLocalIso()` e `dataLocalIso()`, de `app.js`. Não usar `toISOString()` para preencher campo de data.

## Consequências

- Cada módulo adota o padrão na sua etapa do [roadmap de correções](../../backlog/correcoes/ROADMAP_CORRECOES.md).
- O pacote `tzdata` passa a ser dependência, porque o Windows e a imagem Docker não trazem a base de fusos.
