# LC-24 · Biblioteca de login com falhas conhecidas

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
Os tokens de sessão usavam a `python-jose` 3.3.0, com falhas de segurança publicadas. O `asyncpg`, driver de PostgreSQL, também estava instalado no ambiente local, embora a RN-14 só permita SQLite.

## Solução
- Troca pela `PyJWT` 2.15.1, aprovada pelo responsável. Foram quatro pontos de uso, sem refatoração.
- O formato dos tokens é o mesmo (HS256), então **as sessões abertas continuam valendo**.
- O `asyncpg` já não constava no `requirements.txt`. Foi desinstalado do ambiente local, junto com a `python-jose`, e a menção no código foi corrigida.

Em outra máquina: `pip install -r requirements-dev.txt`.

## Verificação
`tests/unit/test_core_base.py`: token vencido, sem assinatura, com outra chave, adulterado e malformado recebem 401. Um token criado pela biblioteca antiga foi aceito pela nova. A suíte completa passa com a `python-jose` desinstalada.
