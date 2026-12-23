# LC-38 · Atalho "Registrar pane"

> **Etapa:** 6 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-06-panes`

## Problema
O endereço `/panes?action=new` só mostrava a lista.

## Solução
O endereço abre a escolha da aeronave e, em seguida, o formulário. Atualizar a página não reabre a janela.

**Correção do achado:** o botão que usa esse endereço está oculto no Dashboard, por escolha anterior do projeto (`dashboard.html`, "a criação agora é pelo menu lateral"). Ele não foi reativado. Se voltar, já funciona.

## Verificação
Chrome, pelo endereço.
