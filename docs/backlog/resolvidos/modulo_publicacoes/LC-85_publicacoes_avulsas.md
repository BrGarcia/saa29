# LC-85 · Publicações avulsas aceitavam dados errados

> **Etapa:** 10.5 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
- Escolher uma aeronave inexistente, ou a mesma duas vezes, dava erro 500.
- As aeronaves a que a publicação se aplica eram gravadas, mas nunca apareciam nem podiam ser mudadas.
- Uma publicação podia ser "substituída" por ela mesma.
- Mais de um anexo podia ser o principal.
- Não havia edição na tela, embora o servidor aceitasse parte dela.

## Solução
**Servidor** (`app/modules/publicacoes/avulsas.py`):

- Aeronave inexistente responde 404 com mensagem; repetida conta uma vez.
- O detalhe devolve `aplicabilidade` (matrículas) e `substituida_por` (nome da nova).
- A edição aceita todos os campos do cadastro. Lista vazia de aeronaves volta para a frota inteira.
- A substituição recusa a própria publicação e o círculo (A → B → A). Voltar a "Vigente" desfaz o vínculo.
- Marcar um anexo como principal desmarca o anterior.

**Tela** (`/publicacoes/avulsas`): botão **Editar** no detalhe, para Encarregado, Inspetor e Administrador, com sistema ATA, situação, sucessora e aeronaves. A lista avisa quando mostra só parte dos resultados.

## Verificação
`tests/unit/test_publicacoes_avulsas.py` (oito casos novos) e `tests/manuais/navegador/test_nav_pane.py`, que cadastra, edita e substitui no Chrome.
