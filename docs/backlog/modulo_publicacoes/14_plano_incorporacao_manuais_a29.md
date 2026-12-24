# Incorporação do `manuais-a29` ao SAA29

> **Etapa 10** · **Data:** 23/12/2026 · **Situação:** concluído e validado em 23/12/2026.

## 1. Decisão do responsável (23/12/2026)

- O `manuais-a29` passa a rodar **dentro** do SAA29 e substitui o módulo atual de manuais.
- Ficam todas as funções dele: links entre PDFs, busca com código de falha do FIM, lado a lado, anotações, impressão e atualização dos manuais.
- Não há registro de quem consulta os manuais.
- Só Administrador, Inspetor e Encarregado atualizam as publicações. Todos consultam.
- Os PDFs ficam no disco, no servidor (VPS) ou no Cloudflare R2.

## 2. O que foi testado antes deste plano

Testes com o acervo real, em pasta temporária. Nada foi alterado no `manuais-a29`.

| Ponto | Resultado |
|---|---|
| Links lidos sem o PyMuPDF | Amostra de 508 documentos: 223.080 de 223.080. Em 28 deles, falta converter um caractere do nome do destino |
| Ponto exato do link dentro do PDF | 13.303 de 13.303 destinos iguais |
| Texto para a busca | 98,6% das palavras iguais, na mesma amostra |
| Tabelas de código de falha do FIM | 4.349 de 4.430 linhas iguais. Nas diferenças vistas, sobra a letra do tipo de alerta, que o programa já remove depois |
| Visualizador com a CSP do SAA29 | Abre, segue o link e mostra dois documentos lado a lado |
| Impressão com a CSP do SAA29 | **Bloqueada:** usa imagem `blob:`, que a política não autoriza |

## 3. O que precisa mudar na junção

1. **Biblioteca de PDF.** O `manuais-a29` usa PyMuPDF, de licença AGPL, recusada no [ADR-004](../../architecture/adr/004-modulo-publicacoes.md). Entram `pikepdf` (MPL-2.0), `pypdfium2` (já usada) e `pdfplumber` (MIT).
2. **Impressão.** Passa a usar imagem `data:`, já permitida. A CSP não é afrouxada.
3. **Moldura.** O visualizador abre dentro da página, e o SAA29 hoje proíbe qualquer moldura (`X-Frame-Options: DENY`). Só as páginas do visualizador passam a `SAMEORIGIN`, que aceita apenas o próprio SAA29.
4. **Login.** Todas as rotas exigem sessão, inclusive a do PDF. O programa original não tem usuários.
5. **Atualização.** Hoje ela lê o CD ou pendrive do próprio computador que roda o programa. Num servidor isso não serve: o envio passa a ser pelo navegador. A leitura direta em localhost foi dispensada na 10.4.
6. **Favoritos e anotações.** Hoje ficam no navegador. Em computador compartilhado, um militar veria os do outro. Passam a ficar no banco, por militar.
7. **Indexação.** Roda em processo separado, para não parar o sistema.

## 4. Onde ficam os PDFs

- O sistema abre os PDFs **do disco** da máquina em que roda. O caminho é configurável. São 1,3 GB, mais 230 MB de índice.
- O **R2 guarda a cópia** do acervo. Um servidor novo baixa dali.
- Motivo: links e índice precisam ler o arquivo, e buscar cada PDF na internet deixaria a consulta lenta.

> **Uso na internet:** os manuais trazem aviso de confidencialidade e de controle de exportação, e a documentação do `manuais-a29` (restrição R-1) excluía internet e serviço externo. Em 23/12/2026 o responsável confirmou ter autorização para esse uso. O acesso continua exigindo login.

## 5. Etapas

Cada uma tem a sua validação.

| Etapa | Conteúdo | Como validar |
|:-:|---|---|
| 10.1 | Leitura do acervo, índice, links e código de falha, sem PyMuPDF. Novo ADR | Comparação automática com o índice atual, no acervo inteiro |
| 10.2 | Telas: catálogo, visualizador, links, busca, lado a lado, revisões e impressão, com login e o visual do SAA29 | Usar pela tela |
| 10.3 | Favoritos, recentes e anotações por militar | Dois usuários no mesmo computador |
| 10.4 | Atualização pelo navegador, com conferência antes de trocar, volta à revisão anterior e cópia no R2 | Atualizar um manual pequeno e desfazer |
| 10.5 | Procedimento do FIM nos detalhes da pane, link nas inspeções e publicações avulsas | Abrir uma pane e chegar ao procedimento |
| 10.6 | Retirada do módulo antigo: telas, tabelas, scripts e registro de acesso, com backup | Suíte completa e conferência das telas |

### Resultado da 10.1

O motor está em `app/modules/manuais/`, sem PyMuPDF. A comparação com o programa original está no [ADR-006](../../architecture/adr/006-modulo-manuais.md). O acervo foi copiado para `var/manuais/acervo`, que o Git ignora.

Ficaram para as próximas etapas:

- **10.4 (feito):** impedir duas leituras do acervo ao mesmo tempo em processos diferentes, e mostrar o andamento na tela.
- **10.5, a decidir:** no índice do FIM, uma mensagem como `AVIONICS` cobre muitas linhas numa célula só. O programa original liga a mensagem apenas à primeira linha de cada trecho, e o SAA29 faz igual. O mecânico vê parte dos procedimentos, e não todos.

### Resultado da 10.2

As telas abrem pelo ícone **Manuais** do menu, em `/manuais`. O módulo anterior continua em `/publicacoes`, só pelo endereço: o atalho saiu da barra a pedido do responsável em 23/12/2026.

- **Prontos:** catálogo, leitura, links entre PDFs, painel de referências, lado a lado, busca com código de falha, sugestões e filtros, revisões e impressão com rodapé de cópia não controlada.
- **Login:** todas as rotas exigem sessão, inclusive a do PDF. Se ela vence durante a leitura, renova sozinha e a página não se perde.
- **CSP:** não mudou. Impressão e miniaturas usam `data:`. Os detalhes estão em [`CSP.md`](../../methodology/CSP.md).
- **Tempo no acervo real:** abrir um documento leva cerca de 0,35 s. O de 1.558 páginas leva 1,1 s.
- **Testes:** os do programa original foram trazidos, com 51 no Chrome.

Mudanças em relação ao programa original:

- Um documento abre sempre na primeira página. O original retomava a última posição guardada no navegador, que aqui pode ser a de outro militar. A retomada volta na 10.3, por militar.
- As ferramentas de anotação do visualizador ficam escondidas até a 10.3.
- As telas não atualizavam sozinhas durante uma leitura do acervo. Corrigido na 10.4.

### Resultado da 10.3

Favoritos, recentes, histórico e anotações ficam no banco, por militar, em três tabelas novas. Cada um vê e altera só o que é seu, em qualquer computador. **Exige `alembic upgrade head`.**

- **Favoritos:** estrela em manuais, capítulos e documentos. Há exportação e importação, inclusive do arquivo do programa antigo (`DATA-ALX.txt`).
- **Recentes e histórico:** o documento reabre na página em que o militar parou.
- **Anotações:** realce, nota e desenho, guardados sozinhos em poucos segundos. O PDF não é alterado. Se o arquivo mudar numa revisão nova, a tela avisa para conferir as posições.
- **Troca de militar:** se outro entra no mesmo navegador, a página que ficou aberta não grava no nome dele.
- **Saída sem envio confirmado:** ao fechar a página, a anotação que faltava enviar fica copiada no navegador. A próxima tela de manuais que o mesmo militar abrir ali confirma o envio e apaga a cópia.

Mudanças em relação ao programa original:

- O histórico guarda **uma linha por documento**, com a data da última leitura, até 500. O original guardava cada abertura. Assim ele serve para voltar ao que se lia, sem virar registro de acesso. Só o próprio militar o vê, e pode limpar.
- Imagem, assinatura e comentário do visualizador ficam escondidos, porque não voltam ao reabrir. O original já fazia assim.

Limitação herdada: a impressão só leva as anotações das páginas que já apareceram na tela.

### Resultado da 10.4

A tela **Atualizar** (`/manuais/atualizar`) aparece só para Administrador, Inspetor e Encarregado.

1. **Escolher a pasta:** o CD ou pendrive original da Embraer, uma pasta `data` ou a pasta de um manual só. Não precisa de ZIP.
2. **Ver o que muda:** manual a manual, com a revisão do acervo e a da pasta. Novos e mais recentes vêm marcados. Até aqui só foi a lista dos arquivos, e não os PDFs.
3. **Confirmar:** os arquivos seguem em partes, com repetição se a rede falhar.
4. **Conferir e trocar:** o servidor confere tamanho, tipo e o MD5 declarado pela Embraer. O manual com problema fica como estava, e os outros entram. Depois a busca e os links são refeitos.
5. **Desfazer:** o manual que saiu fica guardado, com os botões **Voltar a esta revisão** e **Apagar**. Um manual novo pode ser retirado do acervo.

- **Uma operação por vez,** em qualquer processo do servidor. A trava é do sistema operacional e se solta sozinha se o programa cair.
- **Queda no meio da troca:** o manual antigo volta ao lugar quando o servidor inicia ou quando alguém abre a tela.
- **Andamento:** a tela mostra cada passo, e o aviso de busca incompleta se atualiza sozinho para todos.
- **Cópia no R2:** um arquivo por manual, enviando só o que mudou. Sem R2 configurado, a etapa é pulada. **Só foi testada com um R2 simulado**, porque as chaves novas ficam para a etapa 11.
- **Conferência com dados reais:** a mídia original (40.179 arquivos, em três gerações) foi comparada com o acervo em uso, e os 51 manuais deram "Igual". A troca foi ensaiada com cópias de seis manuais reais.

Mudanças em relação ao plano:

- A leitura direta do CD pelo servidor, prevista para o localhost, não foi feita. A escolha da pasta no navegador atende os dois casos com um caminho só.
- O envio em partes do módulo antigo não foi reaproveitado. O LC-26 e o LC-87 passam para a 10.6 e se encerram com a retirada dele.

As revisões guardadas não são apagadas sozinhas. A tela mostra quanto ocupam.

### Resultado da 10.5

- **Pane:** o cartão "Procedimentos do FIM" ficou nos detalhes da pane. Digitar a mensagem (`ADC 001`) leva ao procedimento; se ela estiver incompleta, aparecem as que começam assim. Abaixo vêm **todos** os procedimentos do ATA da pane, sem o corte de 20. Um link abre a busca dos manuais, com AMM, diagramas e peças.
- **Inspeções:** o link de cada tarefa abre a busca dos manuais novos, pelo código do manual (`32-41-00`) quando a tarefa tem um, ou pelo título.
- **Mensagens que cobrem vários procedimentos:** `AVIONICS` passou de 26 para 157 procedimentos. O mesmo valia para outras 13 mensagens CAS e códigos, como `GEN`, `STARTER` e `BATTERY`. Quando são mais de três, cada um aparece recolhido, com o título e as mensagens de manutenção que levam a ele.
- **Avulsas:** LC-85 resolvido, com edição na tela.

Os títulos do FIM às vezes trazem palavras coladas (`ESTÁTICAPRIMÁRIA`). Eles vêm assim nos arquivos da Embraer.

### Resultado da 10.6

| Parte | O que aconteceu |
|---|---|
| Telas, busca, visualizador e envio por ZIP antigos | Removidos, com os scripts e testes deles |
| Sete tabelas do módulo antigo | Removidas na migration `b8e4d2c6a913`. A volta recria as tabelas, vazias |
| Registro de quem consulta | Removido |
| Publicações avulsas | Mantidas em `/publicacoes/avulsas`. A estrela de favorito saiu: só a tela antiga listava os favoritos |
| Configurações | O cartão **Manuais e Publicações** leva a **Atualizar Manuais** e a **Publicações Avulsas** |
| Endereços antigos, inclusive `/m/publicacoes` | Levam a `/manuais`; a busca (`?q=`) é mantida |
| Menu do celular | Abre os manuais novos |
| Código antigo | Fica na etiqueta Git `modulo-publicacoes-antigo` |
| PDFs antigos, em `var/publicacoes` | **Não foram tocados.** Só saem com a autorização do responsável |

Cada achado foi conferido no módulo novo. O LC-86 (índice danificado dava erro 500) também acontecia nele, e foi corrigido.

### Comparação com os PDFs antigos

Feita em 23/12/2026, pelo conteúdo de cada arquivo, sem apagar nada.

| | Antigo (`var/publicacoes`) | Novo (`var/manuais`) |
|---|--:|--:|
| PDFs | 18.760 | 6.080 |
| Conteúdos diferentes | 16.201 | 6.080 |

- **Os 6.080 PDFs novos estão todos no antigo, idênticos.**
- O antigo guarda três gerações do mesmo conjunto: 2010 a 2014, 2015 a 2019 e 2017 a 2020. O novo usa, para cada manual, só a mais recente. Exemplo: FIM de 22/07/2020 e AMM Parte II de 18/11/2020.
- Os 10.121 conteúdos que só existem no antigo são revisões anteriores e os PDFs de ajuda do programa da Embraer. Nenhum manual existe só lá, **mas 112 desenhos do SSM, sim** ([RV-07](../revisao_dos_achados_2026-12-23.md), 24/12/2026).
- **Há outra cópia da mídia original**, em `manuais-a29/acervo`: os 40.179 arquivos são idênticos aos de `var/publicacoes/acervo`.
- Nenhuma publicação avulsa usa a pasta, e o sistema não a lê mais.
- A pasta tem 4,4 GB: 3,8 GB da mídia original, 0,6 GB de índices antigos e sobras de envios de teste.

## 6. Achados da etapa 10

| Achados | Destino |
|---|---|
| LC-01, LC-06, LC-26, LC-77 a LC-84, LC-86 a LC-91 e LC-113 | Encerrados na 10.6, com um registro para cada um em `resolvidos/modulo_publicacoes/` |
| LC-85 | Corrigido na 10.5: as publicações avulsas continuam no SAA29 |
| LC-94 | Encerrado na 10.2 |

O LC-79 (reativar edição arquivada) deixa de existir: a atualização passa a ser por manual, com volta à revisão anterior.

## 7. Cuidados

- A cópia partiu do commit `b07c790` do `manuais-a29`, de 23/12/2026.
- Depois da junção haverá dois programas. O `manuais-a29` pode seguir como versão portátil, mas correção feita em um não chega sozinha ao outro.
- Nenhum PDF nem texto de manual entra no Git. Os testes usam PDFs sintéticos.
- As telas do celular continuam adiadas (etapa 13).
