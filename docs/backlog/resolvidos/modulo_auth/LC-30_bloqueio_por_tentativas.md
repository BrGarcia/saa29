# LC-30 · Bloqueio por senha errada

> **Etapa:** 2 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-02-auth`

## Problema
Depois de cumprir os 15 minutos de bloqueio, a contagem de erros não voltava a zero, e **um único** erro bloqueava a conta de novo. Além disso, a mensagem "conta bloqueada" só aparecia para contas reais, o que permitia descobrir quais logins existem.

## Solução
- Cumprido o bloqueio, a contagem recomeça do zero.
- Login inexistente, senha errada e conta bloqueada recebem a mesma resposta: "Login ou senha incorretos. Após 5 erros seguidos, aguarde 15 minutos."

Com `APP_ENV=development`, o bloqueio continua desligado, como já era.

## Verificação
`tests/security/test_sessao.py`: cinco erros, senha certa durante o bloqueio, login inexistente e retorno após o prazo.
