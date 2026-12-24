# LC-35 · Situação da aeronave: escolha manual, inativação e reativação

> **Etapa:** 3 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-03-aeronaves`

## Problema
- Reativar devolvia a situação antiga, sem olhar panes e inspeções.
- O Dashboard mostrava `INDISPONIVEL` sempre que havia pane aberta, mesmo com a aeronave liberada à mão. O Controle de Frota mostrava outra coisa.
- Concluir uma pane desfazia a liberação manual se restasse outra aberta.
- Não era possível inativar uma aeronave em inspeção.

## Solução
**Decisões do responsável:** o Encarregado também muda a situação, inclusive para inativar e reativar. Uma pane que não compromete o voo pode ficar aberta com a aeronave `DISPONIVEL`. A inspeção não: a aeronave só sai dela quando é encerrada ou quando a aeronave é inativada.

| Evento | Situação |
|---|---|
| Abrir ou restaurar pane aberta | `INDISPONIVEL`. Estocada e em inspeção não mudam |
| Escolha manual, sem inspeção ativa | `DISPONIVEL`, `INDISPONIVEL` ou `ESTOCADA`. Vale até a próxima pane |
| Concluir ou excluir pane, restando outra | Não muda |
| Concluir ou excluir a última pane | `DISPONIVEL`, se estava `INDISPONIVEL` |
| Encerrar a última inspeção | `INDISPONIVEL` com pane aberta; senão, `DISPONIVEL` |
| Inativar | `INATIVA`, mesmo em inspeção, que continua aberta |
| Reativar | Inspeção ativa: `INSPEÇÃO`. Estocada antes: `ESTOCADA`. Pane aberta ou indisponível antes: `INDISPONIVEL`. Senão, `DISPONIVEL` |

- Reativar nunca libera sozinho uma aeronave que estava indisponível.
- O Encarregado muda a situação pela tela Frota, sem acesso à matrícula e ao número de série. O Administrador usa a mesma janela, ou "Alterar Status", em Configurações.
- Inativar pede confirmação, para evitar mudança acidental.
- As duas telas usam uma rota única, `PATCH /aeronaves/{id}/status`. Ao reativar por ela, vale a situação escolhida, exceto com inspeção ativa.
- O Dashboard e a API usada pelo celular mostram a situação gravada, a mesma do Controle de Frota.

**Limite conhecido:** o sistema não distingue `INDISPONIVEL` por pane de `INDISPONIVEL` marcada à mão. Concluir a última pane libera a aeronave nos dois casos, como antes.

## Verificação
`tests/unit/test_situacao_aeronave.py`, `test_aeronaves.py` e `test_dashboard.py`. Ciclo completo no Chrome, em cópia do banco: liberar com pane aberta, recusar em inspeção, inativar em inspeção e reativar. Acesso conferido com os quatro perfis.
