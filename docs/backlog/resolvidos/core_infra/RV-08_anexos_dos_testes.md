# RV-08 · Os testes gravavam na pasta dos anexos reais

> **Origem:** [revisão dos achados](../../revisao_dos_achados_2026-12-23.md) · **Resolvido em:** 24/12/2026 · **Branch:** `fix/rv-08-anexos-de-teste`

## Problema
A suíte usava o `UPLOAD_DIR` do `.env`, que é a pasta dos anexos reais. Cada execução deixava lá os arquivos de exemplo.

## Solução
`tests/conftest.py` cria uma pasta temporária e aponta o `UPLOAD_DIR` para ela. A pasta é apagada quando a suíte termina. Os testes de navegador também a usam. Nada mudou na aplicação.

## Verificação
- `test_suite_grava_anexos_em_pasta_temporaria`, em `tests/unit/test_storage_hardening.py`, falhava antes da correção.
- Suíte completa e testes de navegador: a lista de arquivos de `uploads/` e de `var/uploads/` ficou igual antes e depois.

## O que continua
Os arquivos deixados por execuções antigas não foram apagados. Em 24/12/2026, `uploads/` tinha 470 arquivos, 3 deles anexos do banco, e `var/uploads/` tinha 710, nenhum do banco. A limpeza depende de autorização do responsável.
