# LC-60 · Texto digitado impedia gerar a Ordem de Inspeção

> **Etapa:** 7 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-07-inspecoes`

## Problema
O texto entrava no PDF sem tratamento. Um `<b>` numa observação gerava erro 500, e `<img src>` fazia o servidor tentar abrir o arquivo indicado.

## Solução
- Todo texto do banco é tratado antes de entrar nos dois PDFs e sai como foi digitado, com as quebras de linha.
- **Encontrado na correção:** a tabela de tarefas não dividia uma linha maior que uma página. Agora ela continua na página seguinte.

## Verificação
`tests/unit/test_inspecoes_regras.py`, com marcas abertas, `<img>` e textos de várias páginas. Chrome: os dois PDFs abertos e conferidos.
