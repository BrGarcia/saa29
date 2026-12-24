# LC-102 · Scripts de slots desatualizados

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
`sync_slots_from_md.py`, `generate_mapping.py` e `force_sync_slots.py` dependiam de arquivos que não existem mais. Um deles gravava vazio em coluna obrigatória, e outro usava P/N diferentes dos cadastrados.

## Solução
Foram para `docs/legacy/scripts/`, com a mesma trava dos outros scripts aposentados (LC-07 e LC-99): se chamados, encerram antes de abrir o banco.

Não fazem falta. As posições iniciais vêm de `seed_slots.py`, e as mudanças são feitas em **Configurações → Gerenciar Slots**, com auditoria.

## Verificação
`tests/architecture/test_repositorio_limpo.py` confere a trava sem executar os scripts.
