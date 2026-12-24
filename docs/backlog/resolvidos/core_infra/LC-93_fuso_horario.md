# LC-93 · Datas calculadas em UTC

> **Etapa:** 1 · **Em andamento desde:** 22/12/2026 · **Resolvido em:** 23/12/2026, na etapa 9

## Problema
Depois das 21h de Brasília, várias telas e cálculos já usavam o dia seguinte, porque tomavam a data em UTC. No servidor, o ano do código da pane, o "resolvidas no mês" e a data do pedido tinham o mesmo problema.

## Solução
**Base criada nesta etapa** ([ADR-005](../../../architecture/adr/005-fuso-horario.md)):

- `app/shared/core/tempo.py`, com o fuso da unidade definido em `APP_TIMEZONE`;
- `dataLocalIso()` em `app.js`, ao lado de `hojeLocalIso()`, que já existia;
- pacote `tzdata`, porque o Windows não traz a base de fusos.

**Adotada nos módulos**, cada um na sua etapa:

- [x] Autenticação e efetivo (2). Conferido na etapa 7: não usa data sem fuso
- [x] Equipamentos (4), na etapa 4. O Inventário também mostrava os horários 3 horas adiantados
- [x] Vencimentos e Dashboard (5), na etapa 5
- [x] Panes (6), na etapa 6
- [x] Inspeções (7), na etapa 7
- [x] Encarregado e Pedidos (8), na etapa 8. A tela do Encarregado mostrava os horários 3 horas adiantados
- [x] Calendário (9), na etapa 9. As datas de entrada também passam por uma conversão única
- [x] Data de publicação das edições, em Configurações, na etapa 9

## Verificação
`tests/unit/test_core_base.py`: virada de ano às 23h, data sem fuso e fuso inválido.
