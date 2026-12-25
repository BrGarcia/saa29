# Duas oficinas, etapa 2: Panes e Frota

**Concluída em 24/12/2026** · Migration `d4e8b2f7a603` · [ADR-007](../../../architecture/adr/007-oficinas.md)

## O que mudou

- **Código gravado:** `012/BET/26`, com uma sequência por oficina e por ano. O número sai de uma consulta dentro do próprio INSERT, e por isso duas aberturas ao mesmo tempo não o repetem. As 12 panes do banco em uso mantêm o número que tinham.
- **Uma porta só:** todo acesso a uma pane passa por `_abrir`, em `panes/service.py`. Sem permissão para ver, a resposta é a mesma de uma pane que não existe (`404`); só consulta, `403` ao alterar.
- **Quem vê:** a oficina que está com a pane, a de origem e quem tem consulta. A pane passada adiante sai da lista e fica no filtro "Passadas".
- **Mudar oficina:** Encarregado, Inspetor e Administrador, com o que já foi testado, autor e data. Sai da pane o responsável que não atua em nenhuma das novas.
- **Conclusão:** grava a oficina que resolveu. Só pergunta a quem atua nas duas que estão com a pane.
- **Frota:** a situação da aeronave olha as panes das duas oficinas. Quem não vê a outra lê "Há pendência em outra oficina", sem saber qual nem quantas.
- **Etiquetas:** `Oficinas.etiquetas` e `Oficinas.faixa`, em `oficinas.js`, servem aos próximos módulos. Com uma oficina ativa, nada aparece.
- **Celular:** pergunta a oficina só a quem atua em duas.

## Achados no caminho

- O detalhe da pane nunca dizia quem a concluiu: o nome se perdia na montagem da resposta. Corrigido.
- O teste gravava com `flush` o que o sistema grava com `commit`, e uma recusa da API apagava o que o teste tinha criado antes. A fixture `client` agora grava como o sistema.

## Conferência

No ensaio com uma cópia do banco em uso, as 210 respostas da API por perfil ficaram iguais, a não ser pelo código novo das panes, pela ordem dos sistemas ATA, por quem concluiu e pelos campos novos.

`tests/unit/test_panes_oficinas.py`, `tests/architecture/test_migracao_oficinas.py`, `tests/security/test_varredura_oficinas.py` e `tests/navegador_oficinas/test_nav_panes.py`.
