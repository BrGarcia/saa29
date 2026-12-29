# Changelog

Todas as mudanças notáveis deste projeto são documentadas aqui.

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e aderente ao [Versionamento Semântico](https://semver.org/lang/pt-BR/).

---

## [Não lançado] — duas oficinas (v1.7)

Duas oficinas, ELT (Eletrônica) e ELE (Elétrica), na branch `feature/oficinas-bet-bei` ([ADR-007](../architecture/adr/007-oficinas.md)). A Elétrica fica inativa até a entrada dela.

### Added
- **Oficinas:** cadastro com ELT ativa e ELE inativa. Exige `alembic upgrade head` (`c1a7e5d3b901`).
- **Efetivo:** especialidade em lista, oficinas em que o militar atua e janelas que ele só consulta. Os Encarregados começam nas duas.
- **Panes:** os 42 capítulos ATA do AMM Parte 1 (1651), no lugar dos 8 de antes.
- **Banco de teste das duas oficinas:** `python -m scripts.oficinas.banco_teste` e `python scripts/run_app.py --teste`.
- **Panes:** abertura para uma oficina ou em conjunto, "Mudar oficina" com o que já foi testado, filtro das passadas e etiquetas ELT e ELE. Exige `alembic upgrade head` (`d4e8b2f7a603`).
- **Frota:** oficinas com pane aberta e aviso de pendência na outra oficina.
- **Equipamentos:** cada P/N tem a oficina que o controla, e posições, itens e vencimentos seguem a dele. Exige `alembic upgrade head` (`e7f1c4a9b206`).
- **Vencimentos:** antecedência do aviso por tipo de controle, em Configurações. Os que existem ficam com 30 dias.
- **Frota:** janela "Horas de voo", com lançamento por data, autor e histórico.
- **Ciência de Alterações:** motivo (no inventário) e observação, opcionais, e um cartão por troca de peça. Exige `alembic upgrade head` (`c5e8a1d7f324`).
- **Inspeções:** cada tarefa tem oficina, a inspeção é aberta para uma ou para as duas, e a outra pode ser incluída depois. Ordem de Inspeção e checklist saem por oficina. Exige `alembic upgrade head` (`f3a9d6b1c874`).
- **Pedidos:** oficina definida pelo P/N, escolhida por quem cadastra ou em branco ("Sem oficina"), quando o pedido é das duas. Exige `alembic upgrade head` (`a7c2e5b8d914`).
- **Dashboard:** a parte de cada oficina ao lado do total, só com mais de uma à vista. Inspeções Ativas vai da DPE mais próxima para a mais distante: o Mantenedor vê até 7, só com cartão pendente da oficina; Encarregado, Inspetor e Administrador veem todas, em verde as que já têm tudo cumprido. **Ciência:** um bloco por oficina.
- **Pills ELT e ELE** na barra superior, para quem vê mais de uma oficina. Pode marcar mais de uma; nenhuma ou todas marcadas mostra tudo, e cada login começa sem nenhuma. No Dashboard, "Efetivo hoje" também segue a escolha.
- **Configurações:** janela "Oficinas", para ativar ou desativar.
- **Carga inicial de uma oficina:** `python -m scripts.oficinas.carga`, com as planilhas de `docs/modelos_carga`. Confere, mostra a prévia e grava tudo ou nada.

### Changed
- **Siglas das oficinas:** ELT (Eletrônica) e ELE (Elétrica) no lugar de BET e BEI, que continuam só como especialidade do militar. O código das panes acompanha. Exige `alembic upgrade head` (`b2d9f4a6c731`).
- **Panes:** a lista ganhou a coluna "Seção", visível para todos, com as etiquetas das oficinas empilhadas, até três por coluna. A descrição ficou sem elas.
- **Nome:** "MANUTENÇÃO A-29" no login e para quem atua nas duas oficinas; quem atua em uma lê o nome dela.
- **Panes:** o código leva a oficina e fica gravado na abertura: `012/ELT/26` no lugar de `012/26`, com uma sequência por oficina.
- **Panes:** a lista de sistemas ATA traz primeiro os cinco mais usados pela oficina, e a de responsáveis, só quem atua na pane.
- **Inventário e Pedidos:** as exportações ganharam a coluna "Oficina", no fim.
- **Ciência:** "Dar ciência em todos" vale para uma oficina por vez.
- **Calendário:** os vencimentos do dia ficam separados por oficina.
- **Inspeções:** "Finalizar", por oficina, no lugar de "Concluir Inspeção". A última encerra a inspeção e libera a aeronave. A rota `/inspecoes/{id}/concluir` deu lugar a `/inspecoes/{id}/finalizar`.
- **Aeronaves:** o cadastro não aceita mais horas de voo; elas entram pela janela da Frota.
- **Telas:** registro que não existe ou é de outra oficina mostra "Pane não encontrada", no lugar da tela vazia.

### Fixed
- **Panes:** o detalhe volta a dizer quem concluiu a pane, também para quem só consulta.
- **P/N:** os equivalentes mudam de oficina juntos, para a posição e o vencimento não ficarem em oficinas diferentes. A instalação recusada pela oficina diz a causa.
- **Oficinas:** a que tem inspeção por finalizar não pode ser desativada: a outra encerraria a inspeção sem ela.
- **Inspeções:** incluir oficina ou tarefa extra no instante em que a inspeção se encerra é recusado. A posição de uma tarefa nova no tipo fica em branco e vai para o fim.
- **Pedidos:** trocar o P/N na edição muda a oficina sem pedir que a pessoa a corrija, e quem não atua em nenhuma oficina não cria pedido.
- **Celular:** a mudança de acesso vale sem novo login, e a pane nova não trava para quem não atua em nenhuma oficina.
- **Banco:** voltar à versão anterior às oficinas mantém os capítulos ATA usados em publicações avulsas.
- **Servidor:** reiniciar não troca mais o banco pela cópia do R2, e o backup só vale com a confirmação de lá (LC-05). `r2_manager.py restore` agora pede `--se-ausente` ou `--substituir`, que também troca um banco danificado e o guarda como estava.
- **Servidor:** ambiente repassado ao aplicativo (LC-17), endereço real atrás do nginx, com `TRUSTED_PROXIES` (LC-18), e limpezas em um processo só (LC-19). A porta 8000 do contêiner só atende o próprio servidor.

---

## [Não lançado]

Mudanças desde a 1.5.0, já na `main` em 24/12/2026 e ainda sem número de versão nem servidor.

### Added
- **Manuais:** novo módulo em `/manuais`, vindo do `manuais-a29`: catálogo, leitura, links entre PDFs, referências, lado a lado, busca com código de falha do FIM, revisões e impressão. Favoritos, histórico e anotações ficam no banco, por militar. Exige `pip install -r requirements.txt`, `alembic upgrade head` (`c7f3a1e84d62`) e `python -m scripts.manuais.varrer` (ADR-006).
- **Manuais, atualização:** Administrador, Inspetor e Encarregado atualizam em `/manuais/atualizar`, escolhendo o CD, o pendrive ou a pasta de um manual, com comparação antes, volta à revisão anterior e cópia no R2.
- **Manuais, revisão anterior:** o documento que o sumário cita e o DVD não trouxe é completado com o da revisão anterior, com aviso na tela e na impressão (RV-07).
- **Manuais, DVD:** campo **Escolher pasta** também em Configurações; o sistema reconhece `Program` e `Program_Operational` pelo drive, pela pasta do DVD ou pela `Data`.
- **Manuais, edições antigas:** a edição que sai pode ser consultada, com aviso de que não vale para o serviço.
- **Inventário:** conferência com a planilha do SILOMS, somente leitura, com impressão em PDF.
- **Vencimentos no Calendário** e no quadro da semana do Dashboard, por aeronave e dia (LC-112).
- **Vencimentos:** execução com data anterior à última, com confirmação e motivo (LC-111).
- **Panes:** aviso de militar indisponível ao escolher o responsável (LC-110), responsáveis nos detalhes e botão Baixar no anexo.
- **Inspeções:** campo "Executado por", registro de quem lançou a tarefa e de quem cancelou a inspeção. Exige `alembic upgrade head` (LC-64).
- **Ciência de Alterações:** botão "Dar ciência em todos", por categoria, com Desfazer (LC-73).
- **Pedidos:** autor e data da exclusão e da restauração. Exige `alembic upgrade head` (LC-75).
- **Documentação:** leitura completa do código em `docs/backlog/achados_leitura_completa_2026-12.md` e documentos atualizados com a situação de dezembro de 2026. Em 24/12/2026, `docs/ia` e os demais documentos vigentes foram conferidos com o código.

### Changed
- **Menu:** o ícone de publicações abre os manuais novos, também no celular.
- **Panes:** o cartão do FIM leva ao procedimento pela mensagem de falha e lista todos os do ATA (LC-89).
- **Inspeções:** o link da tarefa abre a busca dos manuais novos.
- **Publicações avulsas:** edição na tela, com situação, sucessora e aeronaves (LC-85).
- **Publicações avulsas:** a busca ignora acento e maiúsculas (LC-94).
- **Ciência de Alterações:** o item fica na tela até alguém dar ciência, sem prazo de 90 dias, e o total é o real (LC-73).
- **Pedidos:** aeronave inativa é aceita, com aviso (LC-75).
- **Calendário:** o dono do evento e o Encarregado também excluem; o ícone saiu dos tipos de evento. Exige `alembic upgrade head` (LC-70).
- **Inventário:** a coluna "S/N (SILOMS)" passou a se chamar "S/N (SAA29)", que é o que ela mostra.
- **Tokens de sessão:** `python-jose` trocada por `PyJWT`. As sessões abertas continuam valendo. É preciso rodar `pip install -r requirements-dev.txt` (LC-24).
- **Mobile:** o Service Worker vale só para `/m/`, busca primeiro no servidor e não barra mais a fonte (LC-13, LC-96, LC-97).
- **Configuração:** nova variável `APP_TIMEZONE` e `.env.example` igual aos padrões reais (LC-16, LC-93).
- **Efetivo:** coluna "Situação hoje", com os indisponíveis segundo o Calendário (LC-110).
- **Dashboard:** caixa "Efetivo hoje", ao lado do Calendário (LC-110).
- **Aeronaves:** `DISPONIVEL` com pane aberta é respeitado no Dashboard; a inspeção trava a situação; dá para inativar em inspeção; reativar recalcula (LC-35).
- **Frota:** o Encarregado muda a situação da aeronave, inclusive para inativar e reativar (LC-35).
- **Aeronaves:** data de início de operação opcional. Exige `alembic upgrade head` (LC-03).
- **Inventário:** o Mantenedor ajusta número de série e transfere item de outra aeronave, com confirmação (LC-108).
- **Inventário:** P/N que só muda depois do último "-" é aceito na mesma posição (LC-04).
- **Inventário:** quem instalou e quem removeu ficam registrados separadamente. Exige `alembic upgrade head` (LC-43).
- **Vencimentos:** a segunda prorrogação soma ao prazo já estendido, e cancelar volta à anterior (LC-55).
- **Vencimentos:** a prorrogação avisa faltando 7 dias (LC-02).
- **Panes:** todos os perfis atribuem a pane a qualquer militar ativo, ao criar e depois (LC-34).
- **Panes:** lista paginada, com o total de registros (LC-37).
- **Inspeções:** lista paginada (LC-37); tipo sem tarefas só gera aviso (LC-62); a confirmação e o aviso final seguem a RN-15 (LC-67).
- **Erros de validação:** as telas mostram o campo e o motivo (LC-41).
- **Login:** depois de entrar, volta à página que o usuário tentou abrir (LC-29).
- **`reset_admin.py`:** pede a conta e a senha, em vez de usar o `.env` (LC-100).

### Removed
- **Sobras:** `INICIO.MD`, `migration_log.txt`, `templates/`, `scratch/` e `seed_equipamentos.py` (LC-105).
- **Módulo antigo de manuais:** telas, busca, visualizador, envio por ZIP, scripts `scripts/publicacoes` e registro de acesso. `/publicacoes` leva a `/manuais`. Exige `alembic upgrade head` (`b8e4d2c6a913`), que apaga sete tabelas; faça uma cópia do banco antes.
- **Publicações avulsas:** a estrela de favorito, que nenhuma tela listava.
- **API `/efetivo/`** e tabela `indisponibilidades`, que não tinham tela. Exige `alembic upgrade head` (LC-110).

### Security
- **Repositório:** credenciais mascaradas em documentos, backup de banco fora do versionamento e dois scripts destrutivos aposentados (LC-07, LC-08, LC-99 e parte do LC-106).
- **CSP** enviada também nas respostas de erro (LC-11).
- **`/docs`, `/redoc` e `/openapi.json`** desativados (LC-12).
- **Senha:** trocar a senha encerra na hora os acessos abertos (LC-31).
- **Login:** a mensagem não revela mais se a conta existe (LC-30).

### Fixed
- **Testes:** a suíte não grava mais na pasta dos anexos reais (RV-08).
- **Sessão:** o login não aparece mais fora de hora ao clicar em um link (LC-118).
- **Carga inicial:** nomes corretos dos tipos de controle CRI, DWL e RBA.
- **Formulários:** campo obrigatório só com espaços é recusado com aviso, em Inspeções, Efetivo, Publicações avulsas e Inventário (LC-117).
- **Inspeções:** acentuação das mensagens (LC-116).
- **Instalação nova:** as migrations voltam a criar um banco do zero (LC-115).
- **Scripts:** a carga inicial só cria o que falta (LC-103). A limpeza dos dados de teste apaga só panes e inspeções, com cópia do banco e confirmação (LC-101).
- **Configurações:** aviso em inglês e restos de desenvolvimento (LC-98).
- **Manuais:** índice danificado mostra o que fazer, e **Verificar acervo** o refaz (LC-86).
- **Publicações avulsas:** aeronave inexistente ou repetida, aplicabilidade invisível e dois anexos principais (LC-85).
- **Publicações:** o botão Cancelar volta a funcionar ao retomar um envio agendado.
- **Sessão:** detalhes de pane e de inspeção, sem sessão, levam ao login (LC-15).
- **Sessão:** sair com o acesso vencido, usar duas abas e navegar depois de 15 minutos (LC-27, LC-28, LC-29).
- **Bloqueio:** a contagem de erros volta a zero ao fim dos 15 minutos (LC-30).
- **Panes:** a foto é gravada antes de ser tratada (LC-25).
- **Inventário:** a carga pela planilha não grava mais número de série inventado e lista o que não foi importado (LC-04).
- **Inventário:** data da remoção, P/N conferido na instalação, ordem de exibição, horários, filtro e mensagens (LC-44 a LC-51, LC-93).
- **Vencimentos:** a mesma situação na tela, no Dashboard e nos PDFs, calculada pela data (LC-02).
- **Vencimentos:** posição inativa, posição vazia, nomes repetidos, consulta por item e carga de regras (LC-53, LC-54, LC-57 a LC-59, LC-107).
- **Panes:** anexo em PDF abre na janela (LC-10); horários da exportação e dos detalhes (LC-36); sistema ATA pode ser retirado, e código inexistente tem mensagem clara (LC-32, LC-39).
- **Inspeções:** PDFs aceitam qualquer texto, usam o horário local e a ordem do Inventário (LC-60, LC-65); exportação completa (LC-61); tarefa desativada não entra (LC-62); aeronave estocada volta a estocada (LC-63); aviso de duração visível (LC-66).
- **Ciência de Alterações:** serial que saiu em troca no mesmo dia, horário local e ciência só do que existe (LC-72, LC-74, LC-93).
- **Todas as telas:** gravar com o sistema aberto em duas abas (LC-114).
- **Calendário:** data sem fuso, dias vizinhos do mês, visão anual, avisos de falha e edição de evento com tipo desativado (LC-69, LC-70, LC-93).
- **Calendário:** acentuação da tela e dos tipos "Férias" e "Serviço". Exige `alembic upgrade head` (LC-71).
- **Pedidos:** campos em branco, observação que não se apagava, data do pedido à noite, paginação e busca sem acento (LC-75, LC-76, LC-93, LC-94).
- **Core:** versão da API correta e mesmo banco padrão no `run_app.py` (LC-21, LC-22).

---

## [1.5.0] - 2026-08

### Added
- **Publicações:** consulta ao acervo técnico, com busca no conteúdo, árvore de navegação, visualizador em PDF.js, favoritos, publicações avulsas e FIM. Gestão de edições e envio pela web, com processamento imediato ou agendado.
- **Pedidos:** controle de pedidos de material, com número informado pelo usuário.
- **Encarregado:** ciência das alterações em panes, inspeções, inventário e vencimentos.
- **Mobile:** instalação no celular, frota agregada e página da aeronave com quatro abas.
- **Vencimentos:** histórico de execuções que não pode ser alterado.
- **Segurança:** cabeçalhos adicionais, limites de requisição por rota e configuração centralizada.
- **Inventário:** cadastro, edição, inativação e exclusão de slots e itens em `/configuracoes`, com justificativa e trilha em `auditoria_dados_mestres`.
- **Inventário:** ordem de exibição dos slots e importação XLSX validada contra as posições cadastradas.

### Changed
- **Configurações:** página exclusiva do administrador, por decisão de produto.
- **Inspeções:** campos de manual e código da tarefa no catálogo.
- **Banco:** `sistema` e `posicao_xlsx` obrigatórios em `slots_inventario`, com unicidade de posição e sistema.

### Fixed
- Revisão FABLE 5 em todos os módulos: sessão, CSRF, status da aeronave, concorrência, exportação e consultas repetidas.
- Calendário: erro 500 ao ordenar datas com e sem fuso.
- Login por HTTP em ambiente sem SSL.
- **Testes:** encerramento da engine nos testes, que deixava o CI travado.

---

## [1.4.0] - 2026-07-27

### Added
- **Mobile (`/m/`):** primeira versão, com frota, panes e menu lateral.

### Fixed
- **Aeronaves:** o status passa a acompanhar a abertura e a conclusão de panes, respeitando inspeção, estoque e inativação.

---

## [1.3.0] - 2026-07-25

### Added
- **Inspeções (Checklist PDF):** Adicionado o botão `[Imprimir (Checklist)]` na tela Detalhes da Inspeção, permitindo a emissão de relatórios em PDF formatados de acordo com o padrão institucional da Força Aérea Brasileira e alinhados à estrutura de `docs/CHECKLIST Delineamento A-29.pdf`.
- **Backend (Checklist PDF Service):** Endpoint `GET /inspecoes/{inspecao_id}/checklist` e serviço ReportLab (`gerar_pdf_checklist_inspecao`) pré-preenchendo cabeçalho da aeronave/inspeção e inserindo a tabela de *"Vencimentos e Calibrações Controladas da Aeronave"* na seção de Relatório de Voo.
- **Documentação de Checklist & Automação:** Formatados e reestruturados os documentos `docs/CHECKLIST Delineamento A-29.pdf` e `docs/CHECKLIST Liberação EEXD A-29.pdf` no padrão visual oficial das Ordens de Serviço (OS), acompanhados de scripts de geração em `scripts/gerar_pdf_checklist_delineamento.py` e `scripts/gerar_pdf_checklist_liberacao_eexd.py`.

### Fixed
- **Segurança (CSRF em Downloads):** Corrigido o erro 403 Forbidden ("Falha na sincronia de segurança") ao tentar realizar ações de POST/PATCH após o download de arquivos PDF/CSV/XLSX/imagens. O `CSRFMiddleware` (`app/shared/middleware/csrf.py`) agora inspeciona o `Content-Type` real da resposta HTTP antes de emitir um novo token, ignorando respostas de arquivos binários não-HTML para não sobrescrever o cookie do cliente.
- **Segurança (CSP):** Integração do botão `[Imprimir (Checklist)]` realizada via manipuladores de eventos (`addEventListener`) em `app/web/static/js/inspecao_detalhe.js`, sem injeção de scripts/atributos inline, garantindo conformidade com a política `script-src 'self'`.

---

## [1.2.0, complemento] - 2026-05

### Added
- **RBAC v2:** Implementação do novo papel `INSPETOR`, focado exclusivamente em fiscalização e validação, sem permissões de execução. O Enum `TipoPapel`, matriz de permissões (`RBAC.md`) e dependências (`ExecucaoPermitida`, `InspetorOuAdmin`) foram devidamente atualizados.
- Usuário de teste (`inspetor`) adicionado ao seed de desenvolvimento.

### Fixed
- **Segurança (CSRF):** Correção do erro 403 Forbidden ("Falha na sincronia de segurança") ao executar rotas com método `PATCH` (ex: execução de vencimentos) devido a configuração incompleta na biblioteca `fastapi-csrf-protect`.
- **Frontend:** Atualizada a lógica de `apiFetch` em `app.js` para diferenciar corretamente os erros de permissão de RBAC dos erros genuínos de CSRF (ambos retornam 403), exibindo agora a mensagem correta retornada pela API.
- **Frontend (RBAC):** Suporte a múltiplos papéis na tag HTML `data-role` (ex: `data-role="ENCARREGADO,INSPETOR"`) para controle preciso de visibilidade de botões.

---

## [1.2.0] - 2026-04-28

### Fixed
- **Segurança (Auditoria Externa):** Implementação de 22 correções críticas, altas e médias identificadas em auditoria de segurança.
- **CSRF & Cookies:** Bypass de CSRF restrito a ambientes não-produção e flag `secure` dinâmica para cookies de sessão.
- **Headers & CSP:** Remoção de `'unsafe-inline'` da CSP e fortalecimento dos headers de segurança.
- **Autenticação:** Implementação de `refresh_token` seguro (HttpOnly), ajuste de expiração JWT para 15min e rotina de limpeza automática de tokens expirados.
- **Proteção XSS:** Aplicação sistemática de `escapeHtml()` no frontend para manipulações de DOM via `innerHTML`.
- **Arquitetura Zero Trust:** Validação de autenticação e RBAC (papéis) agora aplicada no backend para todas as rotas de páginas HTML, eliminando a dependência exclusiva de checagem client-side.
- **SQL Injection:** Proteção contra injeção em buscas via LIKE utilizando a função utilitária `_escape_like`.
- **Estabilidade:** Correção de double-commit em services, melhoria na concorrência de backups R2 e tipagem estrita em serviços de vencimentos.
- **Domínio:** Status de aeronaves migrado para `Enum` nativo e atualização de senhas padrão de teste para conformidade com requisitos de complexidade.

---

## [1.1.0] - 2026-04-28

### Fixed
- **Segurança (CSP):** Remoção completa de scripts inline e handlers de eventos (`onclick`, `onkeyup`, etc.) em todos os templates HTML para conformidade estrita com a política `script-src 'self'`.
- **Arquitetura Frontend:** Migração da lógica de interface para arquivos `.js` especializados utilizando `addEventListener`, melhorando a manutenibilidade e segurança contra XSS.
- **Bug de Aeronaves:** Identificada a causa do erro 409 (Conflict) ao tentar inativar aeronaves via interface de configurações (Backlog para correção em 1.1.1).

### Added
- Documentação de análise de bug em `docs/relatorio/relatorio_bug_inativar_anv.md`.
- Reforço da infraestrutura de eventos no frontend para todos os modais do sistema.

---

## [1.0.1] - 2026-04-16

### Fixed
- Ordem de importacao dos modelos ajustada para registrar corretamente o mapper de `Instalacao` antes do uso das relations em `Aeronave`.
- Correcao de casting no service de panes para evitar falha de cache em queries de ano.

---

## [1.0.0] - 2026-03-29

### Added
- Filtros avancados de panes por aeronave, texto, status e data.
- Soft delete e restauracao de panes.
- Estrutura inicial de arquitetura web com FastAPI, Jinja2, JS e CSS.
- Suite de testes automatizada e pipeline de validacao.
- Base de seguranca com JWT, RBAC e middlewares de rede.

### Changed
- Ciclo de vida da pane simplificado para `ABERTA -> RESOLVIDA`.
- Conclusao passou a registrar automaticamente o usuario responsavel.

---

## [0.7.0] - 2026-03-31

### Added
- Blacklist de JWT no logout.
- Hardening de seguranca para headers, uploads e login.
- Scripts de ambiente local para bootstrap e execucao.

### Changed
- Endpoints de Aeronaves e Equipamentos passaram a exigir permissao explicita em escrita.

---

## [0.1.0] - 2026-03-27

### Added
- Estrutura inicial do projeto, modelos ORM, schemas Pydantic e documentacao base.
