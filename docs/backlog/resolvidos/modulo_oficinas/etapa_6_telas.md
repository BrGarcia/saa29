# Duas oficinas, etapa 6: seletor, nomes e ativação

**Concluída em 24/12/2026** · Sem migration · [ADR-007](../../../architecture/adr/007-oficinas.md)

## O que mudou

- **Seletor "Ambas, BET, BEI"** nas nove telas que filtram por oficina, para quem vê mais de uma naquela janela. A escolha vale para as outras telas e volta para "Ambas" a cada login.
- **Nomes:** "MANUTENÇÃO A-29" no login e para quem atua nas duas. Quem atua em uma lê o nome dela, e com o seletor em BET ou BEI aparece o da escolhida.
- **Configurações › Oficinas:** ativa ou desativa, com confirmação. A última ativa não pode ser desativada.
- **Pane nova:** com o seletor em uma oficina, ela já vem escolhida.
- **Celular:** quem atua nas duas já escolhe a oficina ao abrir pane, ao concluir pane em conjunto e ao acrescentar tarefa (etapas 2 e 4). Não há seletor.

## Decisões tomadas no caminho

- O seletor não aparece em Efetivo, Manuais, Configurações nem no registro aberto, porque lá nada é filtrado.
- A conferência com o SILOMS segue o seletor, embora seja um envio de arquivo.
- Com uma oficina escolhida, as etiquetas saem, menos a da pane em conjunto.

## Conferência

**Vazamento:** `tests/security/test_vazamento_oficinas.py` chama todas as rotas filtradas como quem é da outra oficina, nos dois sentidos, e como quem só consulta. O texto da vizinha não aparece, abrir um registro dela responde o mesmo que um identificador inventado, e nenhuma gravação muda o banco. Rota nova sem linha nesse teste reprova.

**Sete contas, nove telas:** `tests/navegador_oficinas/test_nav_seletor.py`.
