# LC-19 · Limpezas repetidas em cada processo

> **Etapa:** 12 · **Resolvido em:** 24/12/2026 · **Branch:** `feature/oficinas-bet-bei` (etapa 7 das oficinas)

## Problema
As limpezas de sessões vencidas e de anexos travados rodavam em cada processo do servidor. Não estragavam nada, mas repetiam trabalho e disputavam o banco. O trabalho noturno de publicações, o pior caso, já tinha saído na etapa 10.

## Solução
Uma trava do sistema operacional escolhe um processo. Se ele cair ou for reciclado, outro assume em até um minuto. A trava fica ao lado do banco (`<banco>.limpezas.lock`); se não puder ser criada, o processo registra o erro e limpa assim mesmo. O envio ao R2 usa a mesma ideia: um por vez, e o mais novo por último.

A trava dos manuais foi para `app/shared/core/trava.py`, para os dois usos.

## Verificação
`tests/unit/test_hospedagem.py`.
