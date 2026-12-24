# LC-34 · Regra de atribuição diferente na criação e depois

> **Etapa:** 6 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-06-panes`

## Problema
Ao criar a pane, qualquer perfil escolhia outro responsável. Com a pane aberta, o Mantenedor só podia assumir para si, e o Inspetor não podia atribuir. Um militar inativo era aceito.

## Solução
**Decisão do responsável (22/12/2026):** o Mantenedor pode atribuir a outro militar nos dois casos. O efetivo é reduzido, e a escolha é pela praticidade.

- Uma só regra na criação e depois dela: qualquer perfil atribui a qualquer militar **ativo**. Isso inclui o Inspetor, que já podia ao criar.
- O campo "Responsável" e o botão "Delegar" aparecem para todos.
- Os detalhes da pane mostram quem são os responsáveis. Antes, só a lista mostrava, e apenas um.

## Verificação
`tests/unit/test_panes_regras.py` e Chrome, como Mantenedor e Inspetor.
