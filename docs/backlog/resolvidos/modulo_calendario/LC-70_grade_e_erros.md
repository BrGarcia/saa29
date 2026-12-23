# LC-70 · Grade do mês, visão anual e avisos de erro

> **Etapa:** 9 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-09-calendario`

## Problema
Os dias vizinhos do mês vinham vazios, e só 4 eventos por dia apareciam, sem aviso. A visão anual não contava evento que atravessa um mês inteiro. Falha ao salvar ou excluir não era tratada.

## Solução
- A consulta do mês inclui os dias vizinhos mostrados na grade.
- O aviso "+N no dia", que leva à visão do dia, existe desde a etapa 5.
- A visão anual conta o evento em todos os meses que ele toca.
- De 31/01, o botão Próximo vai para fevereiro. Antes, pulava para março.
- Se a gravação falhar, a janela continua aberta com o que foi digitado. O botão fica travado durante o envio, para dois cliques não criarem dois eventos.
- Se a consulta falhar, a grade avisa, em vez de parecer um mês sem eventos. Resposta atrasada de outro período é descartada.
- A entrega prevista de inspeção aparece como "Dia todo" na visão do dia.
- O filtro "Tarefas" saiu: não havia nada para ele mostrar.

**Pedidos do responsável na validação (23/12/2026):**

- **Exclusão:** o dono do evento e o Encarregado também excluem. Antes, só o Administrador (decisão antiga DÚVIDA-08). O autor e a data da exclusão continuam registrados.
- **Ícone:** o campo saiu dos tipos de evento. Ele guardava um texto que repetia o nome no Calendário, como "FERIAS Férias". A entrega prevista também aparecia como "DPE DPE". Migration `a6c1e9d27b84`, que apaga a coluna; os textos antigos ficam só no backup.

## Verificação
Chrome, com falhas e atrasos simulados, dois cliques seguidos e evento de abril a julho.
