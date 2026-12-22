# LC-25 · Foto anexada podia não ser encontrada pelo processamento

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
Ao anexar uma foto, o sistema responde e trata a imagem em seguida, em outra conexão com o banco. A gravação do anexo dependia da ordem interna do FastAPI, que muda a partir da versão 0.118. Ao atualizar a biblioteca, o tratamento poderia não achar o anexo.

## Solução
A rota passou a gravar o anexo antes de agendar o tratamento. É o único ponto do sistema que usa esse recurso. A versão do FastAPI já estava fixada, e o motivo ficou anotado no `requirements.txt`.

## Verificação
`tests/unit/test_core_base.py`: confere que a gravação ocorre antes da tarefa. Falhava antes da correção.
