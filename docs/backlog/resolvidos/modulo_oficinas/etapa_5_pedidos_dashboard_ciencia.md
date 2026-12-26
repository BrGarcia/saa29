# Duas oficinas, etapa 5: Pedidos, Calendário, Dashboard e Ciência

**Concluída em 24/12/2026** · Migration `a7c2e5b8d914` · [ADR-007](../../../architecture/adr/007-oficinas.md)

## O que mudou

- **Pedidos:** o P/N do cadastro define a oficina, e outra versão do mesmo equipamento também serve. Fora do cadastro, a pessoa escolhe ou deixa em branco. O pedido em branco aparece para as duas, como "Sem oficina". P/N de oficina em que a pessoa não atua é recusado com aviso.
- **Contrato:** Pedidos pergunta a oficina do P/N por `OficinaDoPnLookup` (`app/shared/contracts.py`) e continua sem importar Equipamentos.
- **Calendário:** vencimentos só das oficinas que a pessoa vê, separados por oficina no mesmo dia. Férias, serviços e previsões de inspeção continuam para todos.
- **Dashboard:** o total com a parte de cada oficina, conforme o acesso à janela de cada card. A pane em conjunto conta uma vez no total. A lista da frota no celular segue a mesma regra.
- **Ciência:** a oficina é a que resolveu a pane, a da tarefa ou a do P/N. A tela tem um bloco por oficina, cada um com a própria contagem.

## Decisões tomadas no caminho

- **Só uma oficina ativa:** o pedido de P/N desconhecido fica com ela, porque a tela não mostra a escolha.
- **P/N com versões em oficinas diferentes:** vale o P/N exato. Se ele não estiver no cadastro, o pedido fica para a pessoa escolher.
- **Trocar a oficina de um P/N** não mexe nos pedidos já feitos. A do pedido só é revista quando o P/N dele muda.
- **Desfazer em lote** ignora as ciências de oficina em que a pessoa não atua, sem dizer que existem.

## Conferência

Na cópia do banco em uso, as respostas por perfil ficaram iguais às de antes, a não ser pelos campos novos, pela coluna "Oficina" na exportação de pedidos e pelo identificador interno do evento de vencimento.

Com esta etapa, a varredura não tem mais rota pendente: todas filtram por oficina ou têm a exceção escrita.

`tests/unit/test_cruzados_oficinas.py`, `tests/architecture/test_migracao_oficinas.py`, `tests/security/test_varredura_oficinas.py` e `tests/navegador_oficinas/test_nav_cruzados.py`.
