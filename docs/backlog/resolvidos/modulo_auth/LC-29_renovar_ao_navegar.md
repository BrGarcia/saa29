# LC-29 · Navegar com o acesso vencido levava ao login

> **Etapa:** 2 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-02-auth`

## Problema
A renovação automática só acontecia em chamadas feitas por uma tela já aberta. Quem abria outra página depois de 15 minutos caía no login, mesmo com a sessão ainda renovável.

## Solução
- A página pedida segue no endereço do login (`/login?voltar=...`). O login tenta renovar a sessão e, se conseguir, volta para ela.
- Se for preciso digitar a senha, o usuário também volta para a página que queria.
- Só são aceitos endereços do próprio sistema, para que um link de terceiros não desvie o usuário.

## Verificação
`tests/security/test_sessao.py` e `test_core_base.py`. Conferido no Chrome, inclusive com endereço de outro site.
