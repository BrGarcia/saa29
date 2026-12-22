# LC-03 · Cadastro de aeronave pela tela sempre falhava

> **Etapa:** 3 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-03-aeronaves`

## Problema
A API exigia `data_inicio_operacao`, que o formulário nunca pediu. Todo cadastro pela tela era recusado.

## Solução
**Decisão do responsável:** a data é irrelevante para o uso prático, porque as inspeções são abertas à mão. Ela passou a ser opcional no banco e na API (migration `b4e8f1a26d73`) e continua fora do formulário.

A carga inicial deixou de gravar a data fictícia 01/01/2020. As aeronaves que já a tinham não foram alteradas.

O cadastro também não oferece mais a situação `INSPEÇÃO`, que a API sempre recusou.

## Verificação
`tests/unit/test_situacao_aeronave.py` envia o mesmo corpo da tela. Cadastro feito no Chrome. Migration testada em cópia do banco: ida, volta e ida de novo, com as 22 aeronaves intactas.
