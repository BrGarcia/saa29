# Relatórios periódicos por oficina

> **Status:** ideia futura, sem data e sem código · **Origem:** pedido do responsável em 28/12/2026

## 1. Objetivo

Gerar em PDF um relatório para o chefe, dividido por oficina, em quatro períodos: semanal, mensal, semestral e anual.

O relatório mostra só o que a seção controla. **A disponibilidade da frota fica de fora**, por decisão do responsável: a aeronave pode estar parada por causa de outra oficina.

## 2. Modelos

Há um modelo do semanal (1 página) e um do mensal (3 páginas), com dados fictícios. Os PDFs não vão para o Git. Para gerá-los de novo:

```bash
venv/bin/python docs/backlog/mockups/relatorios/gerar_modelos.py
```

O semestral e o anual ainda não têm modelo.

## 3. Conteúdo

| Assunto | O que mostra |
|---|---|
| **Panes** | Abertas, resolvidas, em aberto e tempo médio de solução. Em vermelho, as que passam de 30 dias |
| **Sistemas** | Os que mais deram pane: no mês, no ano, tempo de solução e quantas seguem em aberto |
| **Pedidos** | Pendentes, com as emergências primeiro, o número e os dias de espera |
| **Controles** | Vencidos, a vencer em 30 dias e executados no período |
| **Efetivo** | Média de militares disponíveis por dia, motivos das ausências e o que já está marcado |
| **Texto do encarregado** | Observações e, no mensal, "Onde preciso de apoio" |

| Relatório | Pergunta que responde | O que tem de próprio |
|---|---|---|
| Semanal | Como estamos agora? | Situação de cada oficina e efetivo da próxima semana |
| Mensal | Melhorou ou piorou? | Comparação com o mês anterior, sistemas e uma página por oficina |
| Semestral | O que se repete? | Evolução mês a mês e sistemas com mais panes |
| Anual | Como foi o ano? | Balanço, comparação com o ano anterior e prioridades |

## 4. Regras

1. **Pane em conjunto** aparece nas duas oficinas e conta uma vez no total, como já faz o Dashboard.
2. **Efetivo sem nomes.** Tipo de evento particular, como consulta médica, entra em "Outros motivos".
3. **Média do efetivo de segunda a sexta.** O sistema não conhece feriados.
4. **Pane excluída** não entra.

## 5. De onde vêm os dados

Tudo já é registrado hoje. A proposta não pede campo novo para calcular os números.

| Dado | Origem |
|---|---|
| Panes por oficina e sistema | `panes`, `pane_oficinas`, `sistemas_ata` |
| Emergências e espera | `pedidos`: `tipo_pedido`, `numero_emergencia`, `data_pedido`, `data_atendimento` |
| Controles vencidos e a vencer | `listar_situacoes`, em `vencimentos/service.py`, que já considera a prorrogação |
| Controles executados | `execucoes_vencimento_historico` |
| Ausências | `calendar_events` e `event_types` |
| Militares da oficina | `usuario_oficinas`, só os ativos |

A biblioteca de PDF (`reportlab`) já está no projeto e é usada em `inspecoes/pdf_service.py`.

## 6. Cuidados

- **O Calendário precisa estar em dia.** Férias, serviço ou consulta que não forem lançados fazem o efetivo parecer maior do que é.
- **Pedido pode não ter oficina** (`pedidos.oficina` aceita vazio). O relatório precisa mostrá-lo à parte, senão ele some.
- **Alguns números só valem no dia em que são gerados.** Controles vencidos em uma data passada e a composição antiga da oficina não ficam guardados. Por isso, a proposta é guardar uma cópia do relatório fechado, que também não muda se alguém corrigir um registro depois.
- **Acesso:** cada pessoa só pode gerar o relatório das oficinas que vê ([ADR-007](../../architecture/adr/007-oficinas.md)). Como o efetivo inclui eventos particulares, a sugestão é liberar só para Encarregado e Administrador.

## 7. A decidir

- [ ] Quem está de serviço conta como ausente da oficina? O modelo usa "sim", como o sistema já faz (LC-110).
- [ ] Um PDF com as duas oficinas, um para cada, ou as duas opções?
- [ ] O limite de 30 dias para destacar a pane em vermelho está bom?
- [ ] Nome da unidade no cabeçalho.
- [ ] O chefe já tem um modelo ou cobra algum número específico?
- [ ] As inspeções entram? Foram retiradas do modelo porque não estavam na lista do responsável.

## 8. Etapas sugeridas

1. Semanal e mensal, com o botão "Gerar relatório" e o campo de observações.
2. Cópia guardada de cada relatório fechado.
3. Semestral e anual.
4. Planilha com os detalhes, junto com o [botão Exportar](botao_exportar.md).
5. Envio automático por e-mail, só se fizer falta.
