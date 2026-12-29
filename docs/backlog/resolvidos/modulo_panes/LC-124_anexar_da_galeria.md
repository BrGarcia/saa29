# LC-124 · Tirar foto ou anexar da galeria, no celular

> **Etapa:** 13 · **Corrigido em:** 29/12/2026 · **Branch:** `fix/lc-119-foto-do-celular` · **Validação do responsável:** pendente

## Problema
- No celular, o botão de foto da pane abria direto a câmera. Não dava para usar uma imagem já guardada no aparelho.
- Na "Nova Pane", a foto escolhida antes de a tela terminar de carregar era ignorada, sem aviso.

## Solução
- Dois botões, na "Nova Pane" e no detalhe da pane: **Tirar foto**, que abre a câmera, e **Anexar imagem**, que abre a galeria. Os dois vêm de `mobile/_foto.html`.
- Na "Nova Pane", a prévia tem o botão **Retirar foto**. Vale a última imagem escolhida, de qualquer origem.
- A foto é aceita desde a abertura da tela, mesmo com rede lenta.
- O limite de 5 MB e o aviso do [LC-119](LC-119_foto_do_celular.md) valem para as duas origens.

O PDF continua só pelo computador: com ele na lista, o aparelho tende a abrir os arquivos em vez da galeria.

## Verificação
Chrome, testes `test_lc124_*`. Falta conferir em um aparelho, porque é ele que decide a janela que abre.
