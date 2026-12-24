# LC-43 · A remoção apagava quem instalou

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
A remoção gravava quem removeu no lugar de quem instalou. Na troca e na transferência acontecia o contrário: quem removeu não era registrado.

## Solução
A tabela `instalacoes` ganhou a coluna `removido_por_id`. `usuario_id` passa a ser sempre quem instalou. A regra vale para remoção, troca, transferência e carga por planilha. Histórico, Inventário e a tela do Encarregado mostram o autor certo de cada evento.

**Remoções antigas:** a coluna fica vazia, porque não há como saber qual das duas pessoas está gravada. As telas continuam mostrando o mesmo nome de antes.

Exige `alembic upgrade head` (`c9a2d7e45f18`).

## Verificação
`tests/unit/test_inventario_regras.py`, nos quatro caminhos. Migration testada em cópia do banco: ida, volta e ida, com as 726 instalações e os índices intactos.
