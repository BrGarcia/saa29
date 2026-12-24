# LC-100 · Script de redefinição de senha podia atingir a conta errada

> **Etapa:** 2 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-02-auth`

## Problema
`reset_admin.py` procurava o login do `.env`. Se não achasse, pegava qualquer administrador: com mais de um, falhava ou trocava a senha da conta errada. Também não desfazia o bloqueio nem encerrava as sessões, e a senha tinha de ser escrita no `.env`.

## Solução
O script lista os administradores ativos, pede qual conta redefinir e pede a senha nova, que não aparece na tela. Só altera a conta indicada, desfaz o bloqueio e encerra as sessões dela. Para os demais usuários, o administrador usa a tela Efetivo.

```
python scripts/maintenance/reset_admin.py [login]
```

## Verificação
`tests/security/test_sessao.py`: só a conta indicada muda; login inexistente, não administrador e senha curta são recusados. Executado em cópia do banco.
