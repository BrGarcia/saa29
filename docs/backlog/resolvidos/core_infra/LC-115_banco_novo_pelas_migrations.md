# LC-115 · Banco novo não podia ser criado pelas migrations

> **Etapa:** 11 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-11-limpeza`

## Problema
Num banco vazio, `alembic upgrade head` parava em `f2b8d4a63c57` com "no such table: event_types".

A migration `994ef3b91511`, de maio, apagava por engano as tabelas do Calendário. A inicialização as recriava depois, e o defeito não aparecia. A migration dos acentos, da etapa 9, passou a precisar da tabela antes disso, e a criação parou. Banco já existente não era afetado.

## Solução
A migration de maio não apaga mais as duas tabelas. É uma exceção à regra de não alterar migration aplicada: não há como corrigir depois, porque a falha acontece no meio do caminho. Bancos já migrados não a executam de novo.

## Verificação
Banco criado do zero comparado com o local: mesmas tabelas, colunas e chaves. `tests/architecture/test_banco_novo.py` agora cria um banco novo a cada execução da suíte.
