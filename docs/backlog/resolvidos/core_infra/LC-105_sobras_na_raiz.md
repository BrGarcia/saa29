# LC-105 · Arquivos que sobraram na raiz

> **Etapa:** 11 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-11-limpeza`

## Problema
`templates/panes/lista.html`, `scratch/`, `migration_log.txt` e `INICIO.MD` não eram usados. O último descrevia uma camada que não existe.

## Solução
Os arquivos saíram do repositório e continuam no histórico do Git. Eram uma tela antiga, um registro de migration, um modelo de documento e quatro rascunhos.

**Não foram tocados** os arquivos da pasta `scratch/` que nunca entraram no Git: uma chave de acesso à VPS e dois scripts de senha. A decisão é do responsável.

## Verificação
Busca por referências no projeto e suíte completa.
