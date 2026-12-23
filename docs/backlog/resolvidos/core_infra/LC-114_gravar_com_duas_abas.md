# LC-114 · Gravação recusada com duas abas abertas

> **Etapa:** 9 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-09-calendario`

## Problema
O cookie CSRF é comum às abas, mas cada página guarda o seu token. Depois que outra aba abria uma página, a gravação na primeira falhava com "Erro de segurança (CSRF). Recarregue a página", e repetir não resolvia.

## Solução
- `apiFetch` busca um token novo e repete a gravação **uma única vez**. Vale para todas as telas que gravam por ele.
- Só repete quando a recusa é do token. O servidor recusa antes de gravar, então a repetição não duplica nada. A recusa por falta de permissão traz um token novo na resposta, e a do token não: é assim que a tela as distingue.
- O login faz o mesmo.
- **A proteção não mudou:** o servidor continua recusando token velho, e outro site não consegue ler o token novo.

## Verificação
`tests/security/test_csrf.py`: diferença entre as duas recusas. Chrome: login e edição de evento com outra aba aberta. O console do navegador ainda registra o primeiro 403, sem efeito para o usuário.
