# LC-103 · Repetir a carga inicial duplicava e sobrescrevia

> **Etapa:** 11 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-11-limpeza`

## Problema
Repetir a carga criava mais 10 panes a cada vez, enchia com itens inventados as posições vazias do Inventário e desfazia o que foi mudado nos tipos de inspeção e nos sistemas ATA. Duas partes gravavam no meio do caminho, sem volta em caso de erro.

Na leitura para a correção apareceram mais dois defeitos:

- `init_db.py`, que roda a cada partida do servidor, abria inspeções de teste fora do modo de produção.
- `init_local.py` apagava o banco sem perguntar e o recriava sem as tabelas de manuais, publicações avulsas e ciência.

## Solução
- A carga só cria o que falta. Dado de teste só entra se ainda não houver nenhum do mesmo assunto.
- Os itens de teste nascem com os controles de vencimento do P/N.
- Tudo é gravado de uma vez, no fim.
- `init_db.py` cuida só do essencial: administrador, frota e catálogos básicos.
- `init_local.py` pede a palavra `RECRIAR` e cria todas as tabelas.
- `seed_equipamentos.py`, marcado para sair, foi removido.

O `seed_calendario` já tinha sido corrigido na etapa 9 (LC-70).

## Verificação
`tests/architecture/test_banco_novo.py`: carga repetida com as mesmas contagens, nomes alterados preservados e posição esvaziada que continua vazia.
