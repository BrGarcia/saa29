# LC-122 · Manuais do sistema na pane do celular

> **Etapa:** 13 · **Feito em:** 28/12/2026 · **Branch:** `fix/etapa-13-mobile` · **Validação do responsável:** 28/12/2026

## Problema
No celular, a pane não levava aos manuais. No computador, ela já listava os procedimentos do FIM. No leitor de PDF, a palavra "Manuais" da trilha quebrava em uma letra por linha.

## Solução
Quando a pane tem sistema, a tela mostra o cartão **Manuais**, com duas listas que abrem no toque:

- **Procedimentos do FIM**, com filtro por mensagem, código ou assunto.
- **Publicações do sistema**: os manuais que têm aquele capítulo, com link direto para ele.

Os links abrem em outra aba, e a pane continua onde estava. A lista de manuais vem da consulta nova `GET /manuais/api/publicacoes?ata=34`. A trilha do leitor voltou a caber em uma linha.

## Limite
O capítulo é reconhecido pelo nome da pasta (`CHAPTER_34`). Manual sem pasta por sistema, como o CMM, não aparece na lista.

## Verificação
- No Chrome, em tamanho de celular: `test_lc122_manuais_do_sistema_na_pane_do_celular`.
- Na consulta: `test_publicacoes_do_ata_*`.
- No acervo real, sistema 34: 58 procedimentos e 8 manuais, e os 8 links abriram.

Falta conferir em um aparelho.
