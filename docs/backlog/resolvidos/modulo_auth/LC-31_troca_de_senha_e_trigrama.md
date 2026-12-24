# LC-31 · Troca de senha e trigrama

> **Etapa:** 2 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-02-auth`

## Problema
- Trocar a senha não encerrava o acesso já aberto, que seguia valendo até vencer.
- O trigrama aceitava uma ou duas letras, e também números.
- `observacao` da indisponibilidade não tinha limite de tamanho.

## Solução
- O acesso leva uma impressão da senha com que foi emitido. Mudou a senha, ele deixa de valer na hora. Não foi preciso alterar o banco.
- A redefinição da senha também desfaz o bloqueio por tentativas. Quem redefine a própria senha volta ao login.
- O trigrama tem exatamente três letras, gravadas em maiúsculas. Continua opcional na API.
- `observacao` saiu junto com o recurso (LC-110).

**Ao atualizar o sistema:** os acessos já abertos são renovados sozinhos, sem novo login.

## Verificação
`tests/security/test_sessao.py`: acesso recusado logo após a troca, bloqueio desfeito e formatos de trigrama.
