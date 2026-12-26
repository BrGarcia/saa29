# Roadmap das duas oficinas: ELT (Eletrônica) e ELE (Elétrica)

Este roadmap transforma as decisões de `docs/plano_oficinas_bet_bei.md` em oito etapas, divididas por módulo. É uma etapa por vez, com teste seu no final de cada uma, e a Eletrônica continua funcionando o tempo todo.

> **Situação:** o código das oito etapas ficou pronto em 24/12/2026, por ordem do responsável. As etapas 7 e 8 seguem abertas só no que depende do servidor e da Elétrica: [`ROTEIRO_SERVIDOR.md`](ROTEIRO_SERVIDOR.md) e [`ROTEIRO_ELETRICA.md`](ROTEIRO_ELETRICA.md). Todas ficam em uma só branch, `feature/oficinas-bet-bei`, com um commit por etapa. As branches por etapa, citadas abaixo, não foram usadas. A validação com o responsável é no fim. O que depende de outras pessoas está em [`PENDENCIAS.md`](PENDENCIAS.md).

## Etapas

- [x] **1 · Estrutura:** Oficinas, Contas, filtro de acesso e capítulos ATA
- [x] **2 · Panes, como piloto:** Panes e Frota
- [x] **3 · Vencimentos e inventário:** P/N, Vencimentos, Inventário e horas de voo
- [x] **4 · Inspeções:** cartões, "Finalizar", Ordem e checklist por oficina
- [x] **5 · Módulos que cruzam os outros:** Pedidos, Calendário, Dashboard e Ciência
- [x] **6 · Telas das duas oficinas e fechamento**
- [ ] **7 · Servidor, só com a Eletrônica**
- [ ] **8 · Entrada da Elétrica**

A ordem segue a sua prioridade (panes, vencimentos e as demais) e o que cada módulo precisa do anterior. As etapas 2 e 4 são as maiores. Da 1 à 6, tudo é feito neste computador.

## O que depende de você

- **Antes da etapa 1:** aprovar este plano e as quatro decisões abaixo.
- **Antes da etapa 3:** entrevistar a Elétrica, porque controle por horas de voo ou sem S/N pode mudar o banco. Ajudam também os 26 P/N conferidos por alguém dela e uma planilha real do SILOMS, guardada fora da pasta do projeto.
- **Antes da etapa 7:** contratar a VPS e confirmar com a chefia que os dados da frota podem ficar nela.
- **Antes da etapa 8:** entregar as duas planilhas preenchidas, os cartões e o checklist da Elétrica.

## Decisões pequenas que faltaram

Sem comentário seu, sigo assim:

1. **Cancelar uma inspeção das duas oficinas:** só quem atua nas duas, ou o Administrador.
2. **Lançar horas de voo:** Encarregado e Administrador.
3. **Pane passada para a outra oficina:** sai da lista de quem passou e fica no filtro "Passadas", só para consulta.
4. **Cartões depois de "Finalizar":** ficam travados. Um cartão extra destrava os daquela oficina.

## O que mudei em relação ao documento de decisões

- **Os campos de cada módulo nascem na etapa dele**, e não todos na etapa 1. Nenhum campo fica meio usado, e dá para voltar atrás um módulo por vez. Antes do servidor, tudo estará pronto do mesmo jeito.
- **As etiquetas ELT e ELE entram já na etapa 2**, para você aprovar o visual junto com o piloto. O seletor continua na etapa 6.

## Regras de todas as etapas

1. Branch própria, a partir da `development`. Um item por vez: teste primeiro, código depois, commit próprio.
2. Primeiro o banco, depois o servidor, por último a tela. A tela só esconde o que o servidor já recusa.
3. A oficina vem do cadastro de quem registra ou é informada na tela. O programa nunca assume ELT: registro sem oficina é recusado, menos o pedido, em que ela é opcional.
4. A migração é ensaiada em uma cópia do banco: subir, rodar `alembic check`, contar as linhas de cada tabela e voltar. No banco em uso, só com cópia guardada e o seu aviso.
5. Com só a Eletrônica ativa, comparo as respostas do sistema antes e depois, na cópia. Só podem mudar os campos novos.
6. A Elétrica é testada com contas fictícias, no banco de teste do item 1.9.
7. Fechamento: suíte completa, `ruff`, CSP, documentos do módulo e um registro da etapa em `docs/backlog/resolvidos/`.
8. Você testa com o roteiro "Como validar". Só então a branch entra na `development`. Na `main`, só com o backup confirmado.
9. Problema novo vira item novo, sem ampliar a etapa em silêncio.

---

## Etapa 1 · Estrutura
Branch `feature/oficinas-01-estrutura`

### Oficinas (módulo novo)
- [x] **1.1** Registrar a decisão no ADR-007 e guardar este roadmap em `docs/backlog/oficinas/`, citado em `ROADMAP.md` (como v1.7), `README.md` e `NEXT.md`.
- [x] **1.2** Tabela `oficinas`, com a sigla como chave: ELT ativa e ELE inativa. Todos leem; só o Administrador ativa.
- [x] **1.3** Ligar `app/modules/oficinas/` ao resto: routers e `API_PREFIXES` em `main.py`, `migrations/env.py`, `init_db.py` e `seed.py`, com a carga das oficinas antes da carga dos usuários.

### Contas (`auth`, tela Efetivo)
- [x] **1.4** Tabelas `usuario_oficinas` e `usuario_consultas`. Na migração, os Encarregados recebem ELT e ELE, e os demais, ELT.
- [x] **1.5** Criar e editar gravam as oficinas à parte dos outros campos, porque a proteção do último Administrador usa um caminho próprio em `atualizar_usuario`. O login e `/auth/me` devolvem as oficinas.
- [x] **1.6** Tela: a especialidade vira lista e sugere a oficina. Entram "Atua em" e "Só consulta", com as seis janelas desmarcadas, e a oficina ao lado do nome.

### Filtro de acesso
- [x] **1.7** `Escopo`, em `app/shared/core/escopo.py`, montado em `dependencies.py` a cada requisição. Ele diz o que a pessoa vê em cada janela e em qual oficina ela atua:
  - quem não pode ver recebe 404; quem só consulta e tenta alterar recebe 403;
  - o seletor só estreita o que a pessoa já vê, nunca amplia;
  - oficina inativa não aparece para ninguém.
- [x] **1.8** Teste de varredura em `tests/security/`, com as 115 rotas dos nove módulos. Cada rota está filtrada, é exceção com motivo escrito ou está pendente para uma etapa. Rota nova sem classificação reprova.

### Base de testes
- [x] **1.9** Banco de teste: um script copia o banco, ativa a ELE na cópia e cria contas fictícias de cada perfil e oficina, com a senha pedida na hora. `run_app.py --teste` abre essa cópia, com pasta de anexos própria e sem envio ao R2. Cada etapa acrescenta nela registros fictícios da Elétrica.
- [x] **1.10** `tests/conftest.py` cria as duas oficinas, põe na ELT os usuários de teste sem oficina e permite ligar a ELE em um teste.

### Capítulos ATA (`panes`)
- [x] **1.11** De 8 para os 42 do AMM Parte 1 (1651). O nome antigo só é trocado onde ainda for o original.

**Como validar**
- No sistema de sempre, só mudam a especialidade em lista e os 42 capítulos ao abrir uma pane.
- No banco de teste, criar um Mantenedor com especialidade BEI: a Elétrica já vem marcada, e as consultas, desmarcadas.
- Entrar com cada conta fictícia e navegar pelas telas. O filtro ainda não age: ele chega módulo a módulo, a partir da etapa 2.

## Etapa 2 · Panes, como piloto
Branch `feature/oficinas-02-panes`

### Panes
- [x] **2.1** Banco: código, oficina de origem e oficina que resolveu em `panes`, mais `pane_oficinas` e `pane_mudancas`. A numeração repete a de hoje (`_get_ranking_subquery`, que conta as excluídas), calculada em Python, porque o Alembic não tem a função `ano_local`.
- [x] **2.2** Código gravado na abertura, com sequência por oficina e por ano. Duas aberturas ao mesmo tempo não repetem número.
- [x] **2.3** Abertura com oficina de origem e opção de conjunto. A origem precisa ser uma em que a pessoa atua. Para quem atua em uma só, ela já vem preenchida, e abrir pane pelo celular continua igual.
- [x] **2.4** Filtro em lista, total, exportação, detalhe e anexos, inclusive o download. Veem a pane a oficina que está com ela, a de origem e quem tem consulta. Só altera quem atua na que está com ela. As passadas adiante ficam no filtro da decisão 3.
- [x] **2.5** "Mudar oficina": passa para a outra ou para as duas, com uma frase sobre o que foi testado, autor e data. Podem mudar o Encarregado e o Inspetor da oficina que está com a pane, e o Administrador. O código não muda, e sai da pane o responsável que não atua em nenhuma das novas.
- [x] **2.6** Responsável: só quem atua em uma das oficinas que estão com a pane.
- [x] **2.7** Concluir grava a oficina que resolveu. Na pane em conjunto, o sistema pergunta a quem atua nas duas.
- [x] **2.8** ATA: primeiro os cinco que a oficina mais usou, depois os outros, por número.
- [x] **2.9** Telas: etiqueta só com contorno, verde para ELT e amarela para ELE, e faixa lateral da mesma cor nas listas. É um componente único (`index.css` e `app.js`), que os próximos módulos reaproveitam. Quem vê uma só oficina encontra a etiqueta apenas na pane em conjunto. Endereço sem acesso mostra "Pane não encontrada", em vez da tela vazia de hoje.
- [x] **2.10** `limpar_dados_producao.py` passa a conhecer as tabelas novas.

### Frota (`aeronaves`)
- [x] **2.11** A situação da aeronave continua olhando todas as oficinas, com teste próprio: fechar a última pane da ELT não libera aeronave com pane da ELE.
- [x] **2.12** Etiquetas das oficinas com pane aberta. Quem não tem acesso à outra lê "Há pendência em outra oficina".

**Como validar**
- No sistema de sempre, abrir uma pane, anexar uma foto e concluir. A numeração segue de onde estava, agora com ELT.
- No banco de teste, com o Mantenedor ELE, colar o endereço de uma pane da ELT: "Pane não encontrada".
- Abrir uma pane em conjunto, passar outra para a Elétrica e conferir o que cada conta vê.
- Fechar a última pane da ELT em uma aeronave com pane da ELE: ela continua Indisponível.
- **Parada:** a etapa 3 só começa depois que você aprovar este padrão.

## Etapa 3 · Vencimentos e inventário
Branch `feature/oficinas-03-vencimentos-inventario`

O que a entrevista com a Elétrica trouxer de novo entra aqui como item, antes do código.

### P/N (`equipamentos`)
- [x] **3.1** `modelos_equipamento` ganha a oficina, obrigatória. Os 26 ficam na ELT, menos os que a Elétrica indicar. Posições, itens, instalações e vencimentos herdam do P/N.
- [x] **3.2** Um filtro único por P/N, usado por Inventário e Vencimentos. Em Configurações, o cadastro do P/N pede a oficina, e trocá-la leva tudo junto.

### Vencimentos
- [x] **3.3** Filtro na matriz, nas situações, no histórico e nos controles do item. Executar, prorrogar e cancelar conferem a oficina do P/N antes de gravar.
- [x] **3.4** Antecedência do aviso no cadastro do tipo de controle, em dias. Os cinco de hoje ficam com 30. O aviso de 7 dias da prorrogação não muda.
- [x] **3.5** `calcular_status_vencimento` recebe essa antecedência nos seis lugares que o chamam, inclusive os dois PDFs da inspeção.
- [x] **3.6** Tela de Vencimentos com as etiquetas.

### Inventário
- [x] **3.7** Filtro em P/N, itens, posições, inventário da aeronave, histórico recente e exportação. Instalar, remover e ajustar conferem a oficina.
- [x] **3.8** Planilhas do SILOMS: cada oficina confere e carrega só as próprias posições. A comparação continua conhecendo as posições de todas (`chaves_saa29`), para a linha de uma oficina não virar pista errada na outra.
- [x] **3.9** Tela de Inventário com as etiquetas.

### Horas de voo (`aeronaves`, tela Frota)
- [x] **3.10** Tabela `aeronave_horas`, com valor, data e autor de cada lançamento. O último atualiza a aeronave. A edição comum deixa de aceitar horas, para não existir número sem histórico.
- [x] **3.11** Janela "Horas de voo" com a frota toda, o último valor e a data. Lança quem está na decisão 2, e número menor que o anterior pede confirmação. No router, as rotas vêm antes de `/{aeronave_id}`.

**Como validar**
- No sistema de sempre, a matriz, o inventário e os contadores ficam iguais aos de antes.
- Mudar o aviso de um tipo de controle para 60 dias, ver mais itens "a vencer" e voltar para 30.
- Lançar as horas de três aeronaves e conferir o histórico.
- No banco de teste, o Mantenedor ELE vê só os P/N, as posições e os vencimentos da Elétrica.
- Conferir uma planilha real do SILOMS com uma conta de cada oficina.

## Etapa 4 · Inspeções
Branch `feature/oficinas-04-inspecoes`

### Banco e catálogo
- [x] **4.1** Oficina obrigatória em `tarefas_catalogo` e `inspecao_tarefas`, e a tabela `inspecao_oficinas`. As 10 inspeções atuais ficam com a ELT, e as concluídas já entram finalizadas.
- [x] **4.2** Configurações: cada cartão tem oficina. Reordenar os cartões de uma não mexe nos da outra. Como a ordem é única por tipo no banco, a troca usa só as posições que os cartões dela já ocupam.

### Inspeção
- [x] **4.3** Abrir para ELT, ELE ou as duas. Entram os cartões das escolhidas, sem repetir título dentro da mesma oficina.
- [x] **4.4** Incluir a outra oficina depois. Quem tentar abrir uma segunda inspeção do mesmo tipo recebe essa sugestão.
- [x] **4.5** Todas as oficinas veem a inspeção. Cada uma vê só os próprios cartões e o próprio progresso, ou "Sem cartões abertos".
- [x] **4.6** Os cartões vêm de uma consulta própria, já filtrada. A relação `Inspecao.tarefas` nunca recebe uma lista filtrada: ela apaga do banco o que sai dela, e levaria os cartões da outra oficina.
- [x] **4.7** Executar e acrescentar cartão exigem atuar na oficina dele. O vínculo com pane só aceita pane que a pessoa vê.
- [x] **4.8** "Finalizar" por oficina, no lugar de "Concluir Inspeção", com os cartões obrigatórios dela prontos. Quem aperta é o Encarregado ou o Inspetor dela, ou o Administrador. O popup avisa se há cartão opcional em aberto, qual oficina falta ou se ela é a última. A última encerra a inspeção: a aeronave fica Disponível, ou Indisponível se houver pane aberta.
- [x] **4.9** Duas oficinas finalizando ao mesmo tempo: cada uma grava a sua antes de conferir a outra, para a inspeção não ficar aberta por engano.
- [x] **4.10** Finalizada a oficina, os cartões dela travam. Um cartão extra desfaz a finalização e destrava (decisão 4).
- [x] **4.11** Cancelar, conforme a decisão 1.
- [x] **4.12** `limpar_dados_producao.py` passa a conhecer a tabela nova.

### PDFs (`pdf_service.py`)
- [x] **4.13** Uma Ordem por oficina, com os cartões, o inventário, os vencimentos e o nome dela.
- [x] **4.14** Checklist por oficina. O da Eletrônica não muda. O botão da Elétrica só aparece quando o dela existir.

**Como validar**
- No sistema de sempre, abrir uma inspeção, cumprir os cartões e finalizar. A Ordem e o checklist saem como hoje.
- No banco de teste, abrir para as duas e finalizar pela ELT: a aeronave continua em inspeção. Finalizar pela ELE: ela é liberada.
- Acrescentar um cartão a uma oficina que já finalizou, com a outra ainda pendente: o botão dela volta.
- Com o Mantenedor ELT, conferir que os cartões da ELE não aparecem na tela nem na Ordem.

## Etapa 5 · Módulos que cruzam os outros
Branch `feature/oficinas-05-pedidos-dashboard-ciencia`

### Pedidos
- [x] **5.1** `pedidos` ganha a oficina, opcional. O pedido atual fica com a ELT.
- [x] **5.2** P/N conhecido preenche a oficina. Se não for conhecido, a pessoa escolhe ou deixa em branco. P/N de oficina em que ela não atua é recusado, com aviso.
- [x] **5.3** A busca do P/N passa por um contrato em `app/shared/contracts.py`, para Pedidos continuar separado de Equipamentos.
- [x] **5.4** Filtro em `_query_base`, que já serve a lista, o total, o resumo e a exportação. O número do pedido continua único para todos.
- [x] **5.5** Tela com as etiquetas. O pedido em branco aparece para as duas, como "Sem oficina".

### Calendário
- [x] **5.6** Vencimentos filtrados por oficina. Previsões de inspeção, férias e serviço continuam para todos, e "Consulta" continua sigilosa.

### Dashboard
- [x] **5.7** Cada card mostra o total com a parte de cada oficina, conforme o acesso à janela correspondente. A pane em conjunto conta uma vez no total e aparece na parte das duas.
- [x] **5.8** `get_frota_agregada`, usada pelo celular, com o mesmo filtro.

### Ciência (`encarregado`)
- [x] **5.9** Os seis tipos de alteração seguem a oficina do registro: a pane, pela que resolveu; o cartão, pela dele; inventário e vencimentos, pelo P/N. Vale para lista, contagem, ciência e desfazer.
- [x] **5.10** O botão que dá ciência em tudo vale para uma oficina por vez, nunca para as duas juntas.
- [x] **5.11** Tela separada por oficina.

**Como validar**
- No sistema de sempre, os totais do Dashboard, a Ciência e o Calendário ficam iguais aos de antes.
- Criar um pedido com P/N conhecido e ver a oficina preenchida. Criar outro com P/N desconhecido e deixar em branco.
- No banco de teste, com o Encarregado das duas, dar ciência em tudo da ELT: os itens da ELE continuam pendentes.
- Com uma pane em conjunto aberta, conferir o total e as partes no Dashboard.

## Etapa 6 · Telas das duas oficinas e fechamento
Branch `feature/oficinas-06-telas`

- [x] **6.1** Seletor "Ambas, ELT, ELE" na barra superior, só para quem vê mais de uma oficina ativa. `apiFetch` envia a escolha em um ponto só, e ela volta para "Ambas" a cada login.
- [x] **6.2** Nomes: "MANUTENÇÃO A-29" no login e na visão das duas oficinas. Quem vê uma só lê o nome dela.
- [x] **6.3** Janela "Oficinas" em Configurações, para ativar ou desativar. Fica por último de propósito: antes, ativar a Elétrica mostraria registros ainda sem filtro.
- [x] **6.4** Teste de varredura sem nenhuma rota pendente.
- [x] **6.5** Testes no navegador com sete contas: Mantenedor ELT, Mantenedor ELE, Mantenedor com consulta liberada, Inspetor das duas, Encarregado das duas, Encarregado só da ELE e Administrador.
- [x] **6.6** Celular, sem ajuste visual. Quem atua nas duas passa a escolher a oficina ao abrir pane, ao concluir pane em conjunto e ao acrescentar cartão, porque sem isso o servidor recusaria.
- [x] **6.7** Documentos: manual do usuário, `RBAC.md`, `Database.md`, `referencia-api.md`, `CSP.md`, `docs/ia/` e changelog.

**Como validar**
- No sistema de sempre, só o nome no login muda. Não aparecem seletor nem etiquetas.
- No banco de teste, percorrer as telas com cada uma das sete contas.
- Escolher ELT no seletor, sair e entrar de novo: ele volta para "Ambas".
- Desativar a ELE em Configurações: tudo dela some das telas. Ativar: tudo volta.
- Depois da sua validação, o conjunto pode ir para a `main`, com o backup confirmado.

## Etapa 7 · Servidor, só com a Eletrônica

- [x] **7.1** Concluir a etapa 12 do roteiro de correções: LC-05, LC-17, LC-18 e LC-19.
- [ ] **7.2** Tirar as panes e inspeções de teste com `limpar_dados_producao.py`, com cópia do banco e a sua autorização, para a primeira pane real ser a 001.
- [ ] **7.3** Publicar com HTTPS e conferir o backup, restaurando-o em uma cópia.
- [ ] **7.4** Período de testes de cerca de seis meses, com a Elétrica inativa. O que aparecer vira item novo.

**Como validar**
- Abrir o sistema em outro computador, pelo endereço seguro.
- Reiniciar o servidor e conferir que nenhum dado voltou no tempo.

## Etapa 8 · Entrada da Elétrica
Branch `feature/oficinas-08-carga`

- [x] **8.1** Programa de carga das duas planilhas de `docs/modelos_carga/`. Ele mostra a prévia, aponta os erros por linha e só grava depois da confirmação, tudo ou nada.
- [x] **8.2** Panes antigas entram resolvidas e numeradas pelo ano de abertura, em ordem de data, sem mexer na situação das aeronaves.
- [x] **8.3** P/N, posições, S/N, tipos de controle e a última execução de cada controle. Sem essa data, o controle nasceria vencido. As linhas por horas de voo ficam na planilha até esse controle existir.
- [x] **8.4** O que vem da carga já entra com ciência dada, para não encher a tela do Encarregado.
- [ ] **8.5** Cartões e checklist da Elétrica.
- [ ] **8.6** Ensaio em uma cópia, com alguém da Elétrica conferindo.
- [ ] **8.7** No banco em uso, nesta ordem: backup, carga com a oficina ainda inativa, ativação e contas, criadas pelo Administrador a partir da aba EFETIVO.

**Como validar**
- Na cópia, comparar os próximos vencimentos com o controle que a Elétrica usa hoje.
- Depois da ativação, abrir a primeira pane da Elétrica e conferir que a Eletrônica não a vê.
- Entrar com uma conta da Eletrônica: tudo continua como antes.

---

## Como voltar atrás

- **Durante uma etapa:** a branch não entra na `development`, e o banco volta pela cópia.
- **Depois da ativação:** desativar a Elétrica esconde tudo o que é dela, sem apagar nada. Antes, finalize ou cancele as inspeções em que ela falta finalizar.
- **Carga com erro:** a cópia feita antes dela restaura o banco.

## Fora deste plano

Ciclos, vencimento por horas de voo, a lista real de tarefas da Eletrônica, agrupamento da barra superior e ajuste visual do celular. A tela de TV e a API para o Claude, quando vierem, precisam usar o mesmo filtro.
