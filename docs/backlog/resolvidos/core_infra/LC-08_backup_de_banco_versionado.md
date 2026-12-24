# LC-08 · Backup de banco com usuários versionado no Git

> **Etapa:** 0 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-00-preparacao`

## Problema
O arquivo `saa29_local.db.bak_20260512_180403`, com 5 usuários e seus hashes de senha, estava versionado, assim como `var/db.r2tmp-shm` e `var/db.r2tmp-wal`. O `.gitignore` não age sobre arquivos que já eram versionados.

## Solução
- Os três arquivos saíram do versionamento. As cópias locais continuam no computador.
- O `.gitignore` passou a cobrir também `*.db-shm`, `*.db-wal` e `var/db.*`.
- Um teste novo impede que banco, backup ou `.env` voltem a ser versionados.

Os arquivos continuam no histórico do Git. A limpeza é tratada no [LC-106](LC-106_credenciais_em_documentos.md).

## Verificação
`tests/architecture/test_repositorio_limpo.py`: falhava antes da correção, apontando os três arquivos, e passa depois dela.
