# LC-21 · API informava versão 1.0.0

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
A aplicação se identificava como 1.0.0, embora o projeto estivesse na 1.5.0.

## Solução
A versão agora fica em um só lugar, `app/__init__.py`, e a API a lê de lá.

## Verificação
`tests/unit/test_core_base.py`: a versão da API tem de ser a última do `CHANGELOG.md`.
