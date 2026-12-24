# ADR-006: Módulo `manuais`, a partir do `manuais-a29`

**Data:** 23/12/2026 · **Status:** aceito · **Substitui:** [ADR-004](004-modulo-publicacoes.md)

## Contexto

O `manuais-a29` faz o que o módulo `publicacoes` não faz: segue os links entre PDFs, acha o procedimento do FIM pelo código de falha e mostra dois documentos lado a lado. O responsável decidiu incorporá-lo ao SAA29 no lugar do módulo atual.

Ele lê os PDFs com o PyMuPDF, de licença AGPL-3.0. Essa licença exige entregar o código-fonte completo a quem usa o sistema pela rede, ou comprar a licença comercial. O ADR-004 já tinha recusado a biblioteca por isso.

## Decisão

1. **O motor passa a ser o do `manuais-a29`**, copiado do commit `b07c790` para `app/modules/manuais/`.
2. **O PyMuPDF continua fora.** Cada tarefa usa uma biblioteca de licença permissiva:

   | Tarefa | Biblioteca | Licença |
   |---|---|---|
   | Links e destinos | `pikepdf` | MPL-2.0 |
   | Texto das páginas | `pypdfium2` | Apache-2.0/BSD-3 |
   | Tabelas do FIM | `pdfplumber` | MIT |

3. **Só `leitura_pdf.py` conhece essas bibliotecas.** Trocar uma delas não mexe no resto.
4. **Os PDFs ficam no disco**, em `MANUAIS_ACERVO_DIR`. O índice fica em `MANUAIS_INDICE_DIR`, num SQLite separado do banco do sistema, e pode ser refeito a qualquer momento.
5. **A leitura do acervo roda fora do servidor**: `python -m scripts.manuais.varrer`.

6. **As telas ficam em `/manuais`** e usam o visualizador oficial do PDF.js 6.5.438, sem alteração, em `app/web/static/vendor/pdfjs/`. Os ajustes do SAA29 ficam em arquivos próprios.
7. **O visualizador abre numa moldura.** Só as telas de manuais, o visualizador e o login que volta para elas aceitam moldura, e apenas do próprio SAA29.
8. **O que é de cada militar fica no banco**, e não no navegador, porque os computadores são compartilhados. A exceção é temporária: ao sair da página, a anotação ainda não confirmada fica copiada no navegador, no nome de quem anotou, até a próxima tela dele confirmar o envio.
9. **Anotações vão ao servidor uma a uma**, cada qual com o seu código. Assim duas abas no mesmo documento não se sobrescrevem, e repetir um envio não duplica.
10. **Cada gravação informa o militar da página** (`X-Manuais-Usuario`). Se outro entrou no mesmo navegador, o servidor recusa com 409.
11. **A atualização troca o manual inteiro**, por renomeação no mesmo disco. O que sai fica em `substituidos/`, ao lado do acervo, até alguém apagar. Pode ser consultado em `/manuais/edicoes`, sem entrar no índice.
    O que o sumário novo cita e a mídia não trouxe é completado com a revisão anterior, marcado por um arquivo `.anterior` ao lado do PDF (RV-07).
12. **A troca e a leitura rodam em processo separado** (`scripts/manuais/operar.py`). Assim não param o servidor e terminam mesmo se ele reiniciar.
13. **O andamento e o histórico das atualizações ficam em arquivos JSON**, em `atualizacoes/`, e não no banco. Eles descrevem as pastas do disco e são lidos por processos diferentes; restaurar o banco não pode contradizê-los.
14. **As travas são do sistema operacional** (`app/modules/manuais/trava.py`), e não um arquivo de PID: se o processo morre, soltam-se sozinhas.
15. **No R2, um `.tar` por manual.** São 52 pacotes em vez de 12.727 arquivos, e a unidade é a mesma da atualização.

Continuam valendo do ADR-004 o índice separado do banco e a leitura do acervo fora do servidor. Edições inteiras e índice por edição deixaram de existir em 23/12/2026, com a retirada do módulo antigo (etapa 10.6). A etiqueta Git `modulo-publicacoes-antigo` marca a última versão dele.

## Verificação

Acervo inteiro, comparado com o índice gerado pelo programa original:

| Item | Original | SAA29 | Diferença |
|---|--:|--:|---|
| Documentos, capítulos e manuais | 6.080 · 682 · 51 | iguais | nenhuma |
| Links | 375.267 | 375.267 | mesmo documento e página em todos |
| Destinos dentro dos PDFs | 13.303 | 13.303 | nenhuma |
| Páginas com texto | 58.666 | 58.666 | nenhuma |
| Palavras | 18.439.682 | 99,92% iguais | desenhos e tabelas com letras soltas |
| Procedimentos do FIM | 317 | 317 | nenhuma |
| Códigos de falha | 1.547 | 1.550 | 3 a mais, corretos |

- As 3 falhas a mais estão no FIM, em listas de uma linha só que o programa original pulava.
- Em 1.390 links, a área clicável muda 0,1 ponto, por arredondamento.
- Em 56 links sem nome de arquivo, o registro interno muda, mas eles continuam sem destino nos dois programas.

## Consequências

- Foi corrigido aqui um defeito que segue no programa original: um manual copiado podia ficar invisível até reiniciar, se a pasta mudasse duas vezes no mesmo instante.
- O programa original e o SAA29 seguem separados. Correção feita em um não chega sozinha ao outro.
- Os testes usam PDFs gerados na hora. Nenhum PDF nem texto de manual entra no Git.
