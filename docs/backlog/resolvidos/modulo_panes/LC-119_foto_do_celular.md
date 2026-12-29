# LC-119 · Foto de celular recusada pelo tamanho

> **Etapa:** 13 · **Corrigido em:** 29/12/2026 · **Branch:** `fix/lc-119-foto-do-celular` · **Validação do responsável:** pendente

## Problema
- O limite de 0,5 MB era conferido antes da compressão. A foto de celular, de 2 a 5 MB, era recusada.
- **A compressão nunca tinha efeito.** O módulo de imagem gerava o WebP, mas a gravação (`storage.py`) recusava a extensão `.webp`, e o sistema guardava o original sem avisar. Era assim desde a entrada do módulo, em 01/05/2026.
- Em imagem com muito detalhe, o `imgdiet` desistia e só trocava o nome do arquivo para `.webp`.

## Solução
**Decisão do responsável:** aceitar tudo até 5 MB, comprimir no servidor e avisar quando passar. Reduzir a foto no celular foi descartado, porque o envio precisa ser prático para o mantenedor.

- `MAX_UPLOAD_SIZE_MB` passa a 5, para foto e PDF. O PDF não é comprimido.
- O WebP é gravado e entregue como imagem. O militar continua sem poder enviar `.webp`.
- Quando o `imgdiet` desiste, a imagem é convertida com qualidade 80.
- Uma foto por vez em cada processo, porque a de 12 MP usa cerca de 200 MB de memória.
- Acima do limite, a tela avisa na hora da escolha e nada é enviado. Vale para as quatro telas com anexo de pane.
- Até a foto ficar pronta, aparece "Processando". No celular, só a galeria é atualizada, e o comentário não salvo continua na tela.

| Imagem de teste | Antes | Depois |
|---|--:|--:|
| 12 MP comum | 2,3 MB | 385 KB |
| 12 MP com muito detalhe | 3,7 MB | 640 KB |
| Print difícil de comprimir | 4,8 MB | 1,2 MB |

## No servidor
Se o `.env` tiver `MAX_UPLOAD_SIZE_MB`, trocar para `5`: o valor dele vale mais que o padrão.

## Limite conhecido
Fotos guardadas antes desta correção continuam no tamanho original.

## Verificação
`tests/unit/test_lc119_foto_do_celular.py` e, no Chrome, os testes `test_lc119_*`. Falta conferir com a câmera de um aparelho.
