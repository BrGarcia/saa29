# LC-104 · Geradores de checklist gravavam na pasta errada

> **Etapa:** 11 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-11-limpeza`

## Problema
Os dois scripts gravavam em `docs/`, mas os PDFs ficam em `docs/legacy/`.

## Solução
Os scripts gravam em `docs/legacy/`, sobre os PDFs que já existem.

## Verificação
Os dois geram PDFs com o mesmo texto dos atuais. O teste gravou em pasta temporária.
