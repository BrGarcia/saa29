# LC-05 · Restauração do R2 podia trocar dados mais novos

> **Etapa:** 12 · **Resolvido em:** 24/12/2026 · **Branch:** `feature/oficinas-bet-bei` (etapa 7 das oficinas)

## Problema
A cada partida do contêiner, o banco do servidor era trocado pela cópia do R2, sem comparar datas. O backup era dado como feito mesmo quando falhava, e qualquer leitura recomeçava a espera de dois minutos. Com uso contínuo, a cópia não subia nunca. Um reinício podia levar o banco de volta no tempo.

## Solução
- **O disco é o que vale.** A partida só restaura se não houver banco no disco (`restore --se-ausente`). Se o R2 não responder nesse caso, o servidor não inicia vazio.
- **Restaurar à mão** por cima de um banco pede `restore --substituir`, que antes guarda uma cópia ao lado.
- **O backup é conferido:** a cópia passa por uma verificação antes de subir, e o tamanho é comparado com o que o R2 recebeu. Falhou, tenta de novo em cinco minutos.
- **Só gravação conta**, e a cópia sobe até dois minutos depois da primeira que ainda não foi salva.

## Verificação
`tests/unit/test_r2_manager.py`, com bancos de verdade e uma pasta no lugar do R2, e `tests/unit/test_hospedagem.py`. Falta conferir com o R2 real, no servidor: [roteiro](../../oficinas/ROTEIRO_SERVIDOR.md).
