# LC-41 · Campo vazio gerava a mensagem falsa "já cadastrados"

> **Etapa:** 3 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-03-aeronaves`

## Problema
Enviar nulo em um campo obrigatório violava uma regra do banco, e o sistema dizia que a matrícula ou o número de série já existia.

## Solução
A API recusa campo obrigatório nulo ou em branco e diz qual é. Espaços nas pontas são removidos.

Nas telas, os erros de validação aparecem como "campo: motivo", e não mais como texto técnico. Vale para o sistema todo (`apiFetch`, em `app.js`). Parte dos motivos ainda vem em inglês.

## Verificação
`tests/unit/test_situacao_aeronave.py`; mensagem conferida no Chrome.
