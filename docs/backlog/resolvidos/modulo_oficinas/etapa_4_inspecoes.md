# Duas oficinas, etapa 4: Inspeções

**Concluída em 24/12/2026** · Migration `f3a9d6b1c874` · [ADR-007](../../../architecture/adr/007-oficinas.md)

## O que mudou

- **Tarefas com oficina,** no catálogo e na inspeção. As do banco em uso ficam com a BET, e as inspeções já concluídas entram como finalizadas por ela.
- **Abertura** para uma ou para as duas. A outra pode ser incluída depois, com as tarefas dela para os mesmos tipos. Quem tenta abrir uma segunda inspeção do mesmo tipo recebe essa sugestão.
- **Todas as oficinas veem a inspeção,** cada uma com as próprias tarefas e o próprio progresso. Quem não tem nenhuma lê "Sem cartões abertos".
- **"Finalizar" por oficina,** no lugar de "Concluir Inspeção". O popup avisa se há tarefa opcional em aberto, qual oficina falta ou se é a última. A última encerra a inspeção e libera a aeronave.
- **Depois de finalizar,** as tarefas daquela oficina travam. Uma tarefa extra desfaz a finalização.
- **Cancelar** inspeção das duas exige atuar nas duas, ou ser o Administrador.
- **PDFs:** uma Ordem e um checklist por oficina, com o nome dela. Inventário e vencimentos entram só se a pessoa os vê.
- **Celular:** a tarefa extra pede a oficina, e a folha da tarefa abre só para leitura quando a oficina já finalizou.

## Decisões tomadas no caminho

- **Reordenar** as tarefas de um tipo mexe só nas posições que as da própria oficina ocupam, porque a ordem é única por tipo no banco. Em Configurações, a posição em branco põe a tarefa no fim.
- **Oficina sem nenhuma tarefa** também finaliza, com aviso. Do contrário, a inspeção ficaria presa.
- **Executor:** precisa atuar na oficina da tarefa, e a lista da tela já vem assim.
- A rota `/concluir` foi trocada por `/finalizar`, sem manter a antiga: só a própria tela a usava.

## Conferência

Na cópia do banco em uso, as respostas por perfil ganharam só os campos novos. A migração sobe e desce com as mesmas contagens.

`tests/unit/test_inspecoes_oficinas.py`, `tests/architecture/test_migracao_oficinas.py`, `tests/security/test_varredura_oficinas.py` e `tests/navegador_oficinas/test_nav_inspecoes.py`.

As tarefas e o checklist da Elétrica dependem dela: [PENDENCIAS.md](../../oficinas/PENDENCIAS.md), itens 3 e 4.
