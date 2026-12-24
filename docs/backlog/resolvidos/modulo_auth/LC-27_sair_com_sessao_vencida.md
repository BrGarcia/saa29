# LC-27 · Sair com a sessão vencida não encerrava a sessão

> **Etapa:** 2 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-02-auth`

## Problema
Quem clicava em Sair depois de o acesso vencer (15 minutos) recebia um erro interno. Os cookies ficavam no navegador, e a permissão de renovar a sessão, válida por 7 dias, não era cancelada. Em um computador compartilhado, a sessão podia ser retomada.

O mesmo ocorria quando outra aba tinha trocado o token de segurança (CSRF) desta.

## Solução
- A rota de saída não exige mais sessão válida. Ela apaga os cookies e cancela o que ainda estiver valendo.
- `app.js` busca um token CSRF novo e repete o pedido quando o da página ficou velho.

## Verificação
`tests/security/test_sessao.py`: sair com o acesso vencido, sem acesso, duas vezes seguidas e sem cookie algum.
