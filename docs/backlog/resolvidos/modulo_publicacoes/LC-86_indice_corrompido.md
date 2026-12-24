# LC-86 · Índice corrompido dava erro 500

> **Etapa:** 10.6 · **Resolvido em:** 23/12/2026 · **Branch:** `feature/etapa-10-manuais-a29`

## Problema
Com o arquivo do índice de busca danificado, a busca respondia erro 500, sem dizer o que fazer.

## Solução
**O defeito também existia no módulo novo** e foi corrigido:

- As telas de manuais respondem 503 com a explicação: os PDFs não foram afetados.
- A tela **Atualizar** continua abrindo e avisa.
- **Verificar acervo** confere o arquivo inteiro e refaz o índice se ele estiver danificado. Antes, no Windows, ele não conseguia apagar o arquivo ruim.

A conferência leva cerca de 1 segundo no acervo atual.

## Verificação
`test_indice_danificado_avisa_e_se_refaz`, com o arquivo todo danificado e só o meio.
