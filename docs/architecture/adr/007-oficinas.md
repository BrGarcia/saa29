# ADR-007: Duas oficinas no mesmo sistema

**Data:** 24/12/2026 · **Status:** aceito

## Contexto

O SAA29 atende só a oficina de Eletrônica (BET). A de Elétrica (BEI) trabalha nas mesmas aeronaves, com efetivo, equipamentos e controles próprios, e vai entrar depois de um período de testes no servidor. Cada mantenedor só pode ver a própria oficina, inclusive pelo endereço, e o Encarregado hoje responde pelas duas. As respostas do responsável estão em [`plano_oficinas_bet_bei.md`](../../plano_oficinas_bet_bei.md).

## Decisão

1. **Uma aplicação, um banco e um login.** A oficina é um cadastro (`oficinas`), com a sigla como chave. A sigla já aparece no código das panes e nas etiquetas e não muda. Uma terceira oficina é uma linha a mais.
2. **A Elétrica nasce inativa.** Oficina inativa não aparece para ninguém, nem para o Administrador. Com uma só ativa, as telas não falam em oficina. Desativar esconde, sem apagar.
3. **O perfil diz o que a pessoa pode fazer; a oficina diz em quais registros.** Os quatro perfis não mudam. `usuario_oficinas` diz onde o militar atua; `usuario_consultas`, quais janelas de outra oficina ele só consulta.
4. **Um ponto único de acesso.** `get_escopo` lê o cadastro a cada requisição e entrega um `Escopo` (`app/shared/core/escopo.py`) aos serviços. Login e token não mudam, e a alteração no cadastro vale na hora.
5. **O registro de outra oficina não existe para quem não pode vê-lo:** 404, com a mesma mensagem do registro inexistente. Quem só consulta e tenta alterar recebe 403. Listas, totais, exportações e PDFs filtram na consulta ao banco.
6. **O seletor da tela só estreita.** Vale para listas e totais, nas telas em que aparece. `apiFetch` o envia em toda leitura. Abrir ou alterar um registro depende só da permissão.
7. **Ninguém assume uma oficina.** Ela vem do cadastro de quem registra ou é informada. Só o pedido pode ficar sem oficina, e aparece para todas.
8. **A oficina fica no registro que manda nos outros.** Posição, item, instalação e vencimento seguem o P/N; anexo e responsável seguem a pane; o cartão tem a própria.
9. **A situação da aeronave olha todas as oficinas**, sem filtro.
10. **Um teste percorre as rotas** (`tests/security/test_varredura_oficinas.py`) e reprova a que não usa o escopo nem está na lista de exceções. Outro (`test_vazamento_oficinas.py`) chama todas como quem é da outra oficina.

## Alternativas descartadas

- **Dois sistemas ou dois bancos:** duplicam a frota e os logins, e o Encarregado perde a visão das duas.
- **Perfis por oficina (`MANTENEDOR_BEI`):** cada rota teria de rever a sua lista de perfis, e cada oficina nova multiplicaria os perfis.
- **Coluna de oficina na conta:** não cabe quem atua nas duas nem a consulta por janela.
- **Filtro automático no ORM:** some do código de quem lê a consulta e filtraria também a situação da aeronave.

## Consequências

- Toda rota nova dos módulos com registro de oficina precisa de `EscopoAtual`.
- `Usuario.vinculos_oficina` só é carregado por quem edita o cadastro. Para o acesso, use sempre o escopo.
- A tela de TV e a API para o Claude, quando vierem, usam o mesmo filtro.
