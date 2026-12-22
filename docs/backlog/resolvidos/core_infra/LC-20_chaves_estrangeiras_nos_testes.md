# LC-20 · Testes não verificavam os vínculos entre tabelas

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
A aplicação liga as chaves estrangeiras do SQLite, mas o banco dos testes não ligava. Um código que gravasse um vínculo inexistente passaria nos testes e falharia no uso real.

## Solução
O `tests/conftest.py` passou a ligar `PRAGMA foreign_keys=ON`, como a aplicação faz. Cinco testes falharam, todos por usarem um usuário que não existia no banco. Eles passaram a usar a nova fixture `usuario_id`, que grava um usuário de verdade.

**Nenhum erro novo da aplicação apareceu.** O LC-32 (sistema ATA inexistente) continua aberto, para a etapa 6, e agora pode ser coberto por teste.

## Verificação
Suíte completa com as chaves ligadas: 838 passam e 3 são pulados.
