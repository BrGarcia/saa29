# Duas oficinas, etapa 8: programa de carga da Elétrica

**Programa concluído em 24/12/2026** · Sem migration · Falta o que depende da Elétrica

## O que mudou

`python -m scripts.oficinas.carga`, com as planilhas de `docs/modelos_carga/`:

- **Confere antes:** cada erro diz a aba e a linha, inclusive o que não combina com o sistema.
- **Mostra a prévia:** o que entra, o que já existe, o que fica na planilha e os controles que entram vencidos.
- **Tudo ou nada:** grava só com a palavra `CARREGAR`, depois de copiar o banco.
- **Pode repetir:** o que já entrou é reconhecido.
- **Ciência:** nada do que entra pela carga aparece para o Encarregado.

O código está em `scripts/oficinas/`: `planilhas_carga.py` lê, `gravacao_carga.py` grava e `carga.py` é o comando.

## Decisões tomadas no caminho

- A prévia é a própria carga, feita e desfeita. O que ela mostra é o que será gravado.
- Dado diferente do que o sistema tem é erro, e não troca.
- P/N de outra oficina só muda com `--transferir`.
- Quem resolveu ou executou só vira conta se atuar na mesma oficina: na outra pode haver alguém com o mesmo trigrama.
- A posição aceita P/N equivalente, que só difere depois do último hífen, como o restante do sistema. A coluna Situação da planilha é mais rígida e não é usada.

## Conferência

- `tests/unit/test_carga_oficina.py`: leitura, erros por linha, numeração, repetição, conflitos e o comando com um banco em arquivo.
- Ensaio em uma cópia do banco, com os modelos reais e dados fictícios: 30 P/N, 60 posições, 1.340 S/N, 1.340 controles e 2.000 panes. As 210 respostas consultadas com contas da Eletrônica ficaram iguais, menos a lista comum de tipos de controle.
- Com a Elétrica ativa e esse volume, as telas responderam em menos de 0,3 segundo.

## O que falta

Tarefas e checklist da Elétrica, ensaio com alguém dela e a carga no banco em uso: [`ROTEIRO_ELETRICA.md`](../../oficinas/ROTEIRO_ELETRICA.md) e [`PENDENCIAS.md`](../../oficinas/PENDENCIAS.md).
