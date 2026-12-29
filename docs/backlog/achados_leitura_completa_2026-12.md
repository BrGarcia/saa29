# Achados da leitura completa do código (dezembro de 2026)

> **Data:** 22/12/2026 · **Base:** branch `development`, commit `d38b1da`
> **Regra desta leitura:** nada foi corrigido. Este documento só sinaliza; as correções seguem o [`ROADMAP_CORRECOES.md`](correcoes/ROADMAP_CORRECOES.md).
> **Ambiente:** VPS e hospedagem inativas. Os itens que só aparecem em produção estão marcados com 🌐.

## 1. Como ler

| Marca | Significado |
|---|---|
| 🔴 **Reproduzido** | O defeito foi executado em cópia isolada do projeto e o resultado foi observado |
| 🟠 **Lido** | Confirmado pela leitura do código, sem execução |
| ⚪ **A verificar** | Hipótese plausível que depende de navegador, contêiner ou decisão de regra |

**Severidade:** ALTA = perda de dado, função principal indisponível ou informação de segurança de voo errada. MÉDIA = resultado errado com contorno possível. BAIXA = acabamento, texto ou caso raro.

**Situação:** achado sem marca está pendente. O corrigido recebe **✅ Resolvido** no próprio texto, e a solução é resumida na [seção 18](#18-soluções-aplicadas).

**O que foi lido:** todo o Python de `app/` e `scripts/`, os seeds, o `migrations/env.py` e todo o JavaScript próprio, desktop e mobile. Nos templates, a leitura cobriu a estrutura, os formulários e os scripts; o CSS e o conteúdo de cada migration foram apenas inspecionados.

**Estado geral:** a suíte tem 824 testes (821 passam, 3 são pulados) e o `ruff` está limpo. Nenhum dos achados abaixo é pego pela suíte atual.

---

## 2. Prioridade ALTA

### LC-01 · Publicar uma edição pela tela apaga os PDFs publicados 🔴
- **✅ Resolvido (23/12/2026, etapa 10):** A atualização move os PDFs para o acervo e guarda o manual anterior. [Registro](resolvidos/modulo_publicacoes/LC-01_publicacao_apagava_os_pdfs.md).
- **Onde:** `scripts/publicacoes/publicar.py:630` (`shutil.rmtree(staging_dir)`), com `scripts/publicacoes/indexar.py:418`
- **O que acontece:** o ZIP é extraído em `var/publicacoes/staging/<job>/Manuais/`, a indexação grava esse caminho em `Manual.path` e, no final, o script apaga a pasta. O job termina como CONCLUÍDO.
- **Observado:** publicação de um ZIP de teste retornou código 0, com 4 documentos no catálogo e nenhum arquivo no disco.
- **Impacto:** a edição pode ser ativada e a busca funciona, mas abrir qualquer documento dá 404.
- **Origem:** a etapa "Promover o staging ao acervo definitivo" está prevista em `docs/guides/sugestao_envio.md`, e não foi implementada.
- **Sugestão:** mover o conteúdo para `PUBLICACOES_ACERVO_DIR/Manuais/<rotulo>/` antes de indexar e só então limpar o staging.
- **Até corrigir:** publicar pela linha de comando, com o acervo já na pasta definitiva. O acervo local atual (`19maio26`) usa esse caminho e não é afetado.

### LC-02 · Status de vencimento desatualizado no dashboard e nos PDFs 🔴
- **✅ Resolvido (22/12/2026, etapa 5):** Situação calculada pela data em todas as telas e PDFs; prorrogação avisa faltando 7 dias. [Registro](resolvidos/modulo_vencimentos/LC-02_mesma_situacao_em_todas_as_telas.md).
- **Onde:** `app/modules/dashboard/service.py:108-123`; `app/modules/inspecoes/pdf_service.py:379` e `:736`
- **O que acontece:** esses três pontos usam a coluna `status` gravada, que só muda quando alguém registra uma execução. A matriz de vencimentos e a tela mobile calculam pela data e estão certas.
- **Observado:** um controle vencido há 500 dias aparece como `ok=1, vencido=0` no resumo.
- **Impacto:** a Ordem de Inspeção impressa pode declarar em dia um item vencido.
- **Também:** o dashboard conta itens fora de aeronave, e o contador "prorrogado" é sempre 0, pois esse status nunca é gravado.
- **Sugestão:** usar `calcular_status_vencimento` e a prorrogação ativa, como já faz `get_frota_agregada`.

### LC-03 · Cadastro de aeronave pela tela sempre falha 🔴
- **✅ Resolvido (22/12/2026, etapa 3):** Data de início de operação opcional; o cadastro pela tela funciona. [Registro](resolvidos/modulo_aeronaves/LC-03_cadastro_de_aeronave.md).
- **Onde:** `app/web/static/js/configuracoes.js` (`criarAeronave`), `aeronaves.js`; schema em `app/modules/aeronaves/schemas.py`
- **O que acontece:** a API exige `data_inicio_operacao`, que o formulário não tem nem envia.
- **Observado:** resposta 422, "Field required".
- **Sugestão:** incluir o campo no formulário ou torná-lo opcional no schema.

### LC-04 · Importação de inventário grava números de série inventados 🔴
- **✅ Resolvido (22/12/2026, etapa 4):** Posição fora da planilha não muda, P/N com final diferente é aceito e a tela lista o que não foi importado. [Registro](resolvidos/modulo_inventario/LC-04_carga_inicial_pela_planilha.md).
- **Onde:** `app/modules/equipamentos/xlsx_service.py:199`; `configuracoes.js:1908`; `equipamentos/router.py:479`
- **O que acontece:** para cada posição ausente da planilha, a prévia cria o serial `XXXXXXX-<posição>`. A tela envia todos os itens, inclusive esses, e eles são gravados como reais.
- **Observado:** o serial `REAL-1` instalado foi substituído por `XXXXXXX-RADZ`. Na segunda aeronave o mesmo serial conflita e a posição não é atualizada, mas a resposta diz `sucesso: true`.
- **Impacto:** perda de rastreabilidade do componente. No banco local atual não há nenhum serial desse tipo.
- **Sugestão:** não enviar linhas `NOT_FOUND`, recusar o prefixo no servidor e mostrar `detalhes` na tela.

### LC-05 · Restauração do R2 pode sobrescrever dados mais novos 🌐 🟠
- **✅ Resolvido (24/12/2026, etapa 12):** A partida só restaura sem banco no disco, e o backup é conferido. [Registro](resolvidos/core_infra/LC-05_restauracao_do_r2.md).
- **Onde:** `scripts/start.sh:23`; `scripts/maintenance/r2_manager.py:96-136`; `app/bootstrap/tasks.py:58-59`; `app/bootstrap/events.py:37`
- **O que acontece:** a cada partida o banco local é trocado pelo do R2 sem comparar data nem versão. Além disso, o backup é dado como feito mesmo quando falha, e cada requisição, inclusive de leitura, reinicia a espera de 120 s.
- **Impacto:** com uso contínuo ou falha no envio, reiniciar o contêiner volta o banco no tempo.
- **Contradição:** `docs/methodology/merge_main.md` define que, em VPS, o disco é a fonte de verdade e o R2 é backup.
- **Sugestão:** restaurar só quando não houver banco local. **Resolver antes de reativar qualquer hospedagem.**

### LC-06 · Iniciar um worker derruba uploads em andamento 🟠
- **✅ Resolvido (23/12/2026, etapa 10):** Só a operação sem processo vivo é recuperada na partida. [Registro](resolvidos/modulo_publicacoes/LC-06_envio_derrubado_ao_iniciar.md).
- **Onde:** `app/bootstrap/tasks.py:170-183` (`recuperar_jobs_upload_interrompidos`)
- **O que acontece:** a rotina roda na partida de **cada** worker e marca todo job `ENVIANDO` como falho, abortando o envio.
- **Impacto:** com 2 workers reciclados a cada 1000 requisições, ou com `reload=True` no desenvolvimento, um envio de vários GB pode cair no meio.

### LC-07 · `test_seed_refactor.py` apaga dados do banco configurado 🔴
- **✅ Resolvido (22/12/2026, etapa 0):** script movido para `docs/legacy/scripts/`, com trava de execução. [Registro](resolvidos/core_infra/LC-07_test_seed_refactor.md).
- **Onde:** `scripts/test_seed_refactor.py`
- **O que acontece:** apesar do nome, não é teste isolado. Apaga `slots_inventario` e `modelos_equipamento`, confirma a transação e só depois tenta recriar.
- **Observado, em cópia do banco local:** as duas tabelas foram de 33 e 26 linhas para zero, o seed falhou em seguida por import ausente e restaram 1455 referências órfãs.
- **⚠️ Não execute este script.** Sugestão: removê-lo ou forçar um banco temporário.

### LC-08 · Backup de banco com usuários versionado no Git 🔴
- **✅ Resolvido (22/12/2026, etapa 0):** arquivos fora do versionamento, `.gitignore` ampliado e teste de proteção. [Registro](resolvidos/core_infra/LC-08_backup_de_banco_versionado.md).
- **Onde:** `saa29_local.db.bak_20260512_180403`, na raiz
- **O que acontece:** o `.gitignore` cobre `*.bak_*`, mas o arquivo foi versionado antes dessa regra. Contém 5 usuários com hash de senha.
- **Também versionados sem necessidade:** `var/db.r2tmp-shm` e `var/db.r2tmp-wal`.
- **Relacionado:** ver LC-106, sobre credenciais escritas em documentos.
- **Sugestão:** tirar do versionamento, avaliar limpeza do histórico e trocar as senhas e chaves envolvidas.

---

## 3. Conformidade com a CSP

A varredura de templates e JavaScript próprio **não encontrou** script inline, atributo `on*=`, `javascript:`, `eval` nem `document.write`. A regra central de `docs/methodology/CSP.md` está respeitada. Restam estes pontos:

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-09 | 🟠 | MÉDIA | `static/js/mobile/panes_mobile.js:131` | **✅ Resolvido (etapa 13):** Prévia aparece sem afrouxar a CSP. [Registro](resolvidos/modulo_panes/LC-09_previa_da_foto_no_celular.md). A prévia da foto usa `blob:`, que `img-src` não autoriza: a imagem aparece quebrada. A foto é enviada normalmente. Sugestão que não afrouxa a CSP: ler o arquivo como `data:`, já permitido |
| LC-10 | 🟠 | MÉDIA | `static/js/panes_detalhe.js:597` | **✅ Resolvido (etapa 6):** PDF aberto na janela com o PDF.js, e botão Baixar. [Registro](resolvidos/modulo_panes/LC-10_anexo_em_pdf.md). *Antes:* `<iframe>` de anexo PDF bloqueado por `X-Frame-Options: DENY`. Já registrado em `revisor/achados_panes_iframe_pdf.md`, segue aberto |
| LC-11 | 🔴 | MÉDIA | `app/bootstrap/main.py:117-147` | **✅ Resolvido (etapa 1):** CSP enviada em todas as respostas, inclusive 403, 400 e 500. [Registro](resolvidos/core_infra/LC-11_csp_nas_respostas_de_erro.md). *Antes:* Respostas geradas por middlewares externos saem sem CSP. Observado no 403 do CSRF; pela ordem, vale também para o 400 de host inválido e o 500 genérico |
| LC-12 | 🔴 | BAIXA | `main.py:91-92` | **✅ Resolvido (etapa 1):** `/docs`, `/redoc` e `/openapi.json` desativados. [Registro](resolvidos/core_infra/LC-12_tela_docs_desativada.md). *Antes:* `/docs` depende de CDN e script inline, ambos proibidos pela CSP; a tela tende a ficar em branco. Só existe com `APP_DEBUG=true` |
| LC-13 | ⚪ | BAIXA | `static/sw.js`, `index.css:2` | **✅ Resolvido (etapa 1):** Service Worker não intermedeia mais a fonte externa. [Registro](resolvidos/core_infra/LC-13_fonte_com_service_worker.md). *Antes:* Com o Service Worker ativo, a fonte do Google pode ser barrada por `connect-src` |
| LC-14 | 🟠 | MÉDIA | `aeronaves.js:27`, `configuracoes.js` (prévia XLSX), `vencimentos.js`, `inventario.js`, `inspecoes.js`, `inspecao_detalhe.js` | **✅ Resolvido (etapas 1 a 7):** `escapeHtml` protege atributos e é usado em todas as telas apontadas. [Registro](resolvidos/core_infra/LC-14_texto_sem_protecao_na_tela.md). *Antes:* Dados inseridos em `innerHTML` ou atributo sem `escapeHtml`. A CSP impede a execução de script, mas não a injeção de HTML |

---

## 4. Fundação e infraestrutura

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-15 | 🔴 | MÉDIA | rotas `/panes/{id}/detalhes` e `/inspecoes/{id}/detalhes` | **✅ Resolvido (etapa 1):** Páginas de detalhe sem sessão levam ao login; a API segue com JSON 401. [Registro](resolvidos/core_infra/LC-15_pagina_sem_sessao.md). *Antes:* Sem sessão, mostram JSON 401 em vez de ir para `/login`; as demais páginas redirecionam |
| LC-16 | 🟠 | MÉDIA | `.env.example:11,30,37,38` | **✅ Resolvido (etapa 1):** Modelo de configuração igual aos padrões reais, com teste. [Registro](resolvidos/core_infra/LC-16_env_example.md). *Antes:* Sugere sessão de 480 min (padrão 15), upload de 10 MB (padrão 0,5), pasta `uploads` (padrão `var/uploads`) e PostgreSQL, que a RN-14 proíbe |
| LC-17 | 🟠 | MÉDIA 🌐 | `scripts/start.sh:5,18` | **✅ Resolvido (etapa 12):** `APP_ENV` repassado e pacotes só na imagem. [Registro](resolvidos/core_infra/LC-17_partida_do_servidor.md). |
| LC-18 | ⚪ | MÉDIA 🌐 | limitador e auditoria | **✅ Resolvido (etapa 12):** Endereço real, informado só pelo nginx. [Registro](resolvidos/core_infra/LC-18_endereco_atras_do_proxy.md). |
| LC-19 | ⚪ | MÉDIA 🌐 | `tasks.py:205-250` | **✅ Resolvido (etapa 12):** Limpezas em um processo só. [Registro](resolvidos/core_infra/LC-19_limpezas_uma_vez.md). |
| LC-20 | 🟠 | MÉDIA | `tests/conftest.py` | **✅ Resolvido (etapa 1):** Chaves estrangeiras ligadas na suíte; nenhum erro novo na aplicação. [Registro](resolvidos/core_infra/LC-20_chaves_estrangeiras_nos_testes.md). *Antes:* A suíte não liga `PRAGMA foreign_keys`, como a aplicação faz. Por isso não pega erros como o LC-32 |
| LC-21 | 🟠 | BAIXA | `main.py:90` | **✅ Resolvido (etapa 1):** Versão em um só lugar, conferida com o CHANGELOG por teste. [Registro](resolvidos/core_infra/LC-21_versao_da_api.md). *Antes:* API informa versão 1.0.0; o projeto está na 1.5.0 |
| LC-22 | 🟠 | BAIXA | `scripts/run_app.py:16` | **✅ Resolvido (etapa 1):** `run_app.py` usa o mesmo banco padrão da aplicação. [Registro](resolvidos/core_infra/LC-22_banco_padrao_do_run_app.md). *Antes:* Banco padrão (`./var/db`) difere do da aplicação (`./saa29_local.db`) |
| LC-23 | 🟠 | BAIXA | `shared/core/helpers.py:8-9`, `bootstrap/seed.py:32,44` | **✅ Resolvido (etapa 1):** `app/shared` não importa mais módulos; `print` trocado por log. [Registro](resolvidos/core_infra/LC-23_shared_sem_dependencia_de_modulos.md). *Antes:* `shared` importa módulos de domínio; uso de `print` |
| LC-24 | ⚪ | MÉDIA | `requirements.txt` | **✅ Resolvido (etapa 1):** `python-jose` trocada por `PyJWT`; sessões abertas continuam valendo. [Registro](resolvidos/core_infra/LC-24_biblioteca_de_tokens.md). *Antes:* `python-jose` 3.3.0 tem CVEs conhecidos; `asyncpg` instalado apesar da RN-14 |
| LC-25 | ⚪ | MÉDIA | `get_db` | **✅ Resolvido (etapa 1):** Anexo gravado antes de agendar o tratamento da imagem. [Registro](resolvidos/core_infra/LC-25_gravacao_antes_da_tarefa_de_fundo.md). *Antes:* Ao atualizar o FastAPI para 0.118+, a ordem entre commit e tarefas de fundo muda e o processamento de imagem pode não achar o registro |
| LC-26 | 🟠 | BAIXA | `shared/core/storage.py:122-145` | **✅ Resolvido (etapa 10):** Envio antigo removido; o novo confere código, lista e tamanho. [Registro](resolvidos/modulo_publicacoes/LC-26_partes_locais_sem_validacao.md). *Antes:* No modo local, `upload_id` vira nome de pasta sem validação, a lista de partes é ignorada e cada parte é lida inteira em memória. Exige inspetor ou administrador |

## 5. Autenticação e efetivo

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-27 | 🔴 | MÉDIA | `auth/router.py:315-317` | **✅ Resolvido (etapa 2):** Sair funciona com a sessão vencida e cancela a renovação. [Registro](resolvidos/modulo_auth/LC-27_sair_com_sessao_vencida.md). *Antes:* Sair com a sessão de 15 min vencida dá 401: os cookies ficam e o refresh token de 7 dias não é revogado |
| LC-28 | 🟠 | MÉDIA | `app.js:116-153` | **✅ Resolvido (etapa 2):** Reenvio em até 30 s não encerra as sessões; depois disso, segue tratado como roubo. [Registro](resolvidos/modulo_auth/LC-28_duas_abas_renovando.md). *Antes:* Duas abas renovando juntas: a segunda é tratada como reuso e derruba todas as sessões do usuário |
| LC-29 | 🟠 | MÉDIA | `app.js` e páginas | **✅ Resolvido (etapa 2):** Login renova a sessão e volta à página pedida. [Registro](resolvidos/modulo_auth/LC-29_renovar_ao_navegar.md). *Antes:* A renovação silenciosa só ocorre em chamadas de API; navegar após 15 min leva ao login |
| LC-30 | 🟠 | BAIXA | `auth/service.py:65-89` | **✅ Resolvido (etapa 2):** Contagem zera ao fim do bloqueio e a mensagem não revela a conta. [Registro](resolvidos/modulo_auth/LC-30_bloqueio_por_tentativas.md). *Antes:* Passado o bloqueio, o contador não zera e uma única falha bloqueia de novo; a mensagem revela que a conta existe |
| LC-31 | 🟠 | BAIXA | `auth/service.py`, schemas | **✅ Resolvido (etapa 2):** Trocar a senha encerra o acesso na hora; trigrama com 3 letras. [Registro](resolvidos/modulo_auth/LC-31_troca_de_senha_e_trigrama.md). *Antes:* Trocar a senha não invalida o access token vigente (até 15 min); `observacao` sem limite no schema; trigrama aceita menos de 3 letras |

Os itens LC-27 e LC-28 são resíduos dos achados BUG-01 e RISCO-08 de `auth`, já marcados como corrigidos no revisor.

## 6. Panes e aeronaves

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-32 | 🔴 | MÉDIA | `panes/service.py:211,452` | **✅ Resolvido (etapa 6):** Resposta 404 com mensagem clara, na criação e na edição. [Registro](resolvidos/modulo_panes/LC-32_sistema_ata_inexistente.md). *Antes:* Sistema ATA inexistente gera erro 500 em vez de 404 ou 422 |
| LC-33 | 🔴 | MÉDIA | `aeronaves.html:56-58`, `aeronaves.js:98` | **✅ Resolvido (etapa 3):** Formulário mostra todas as situações e só envia a que mudou. [Registro](resolvidos/modulo_aeronaves/LC-33_editar_aeronave_parada.md). *Antes:* Editar aeronave ESTOCADA ou INATIVA envia status vazio e dá 422 |
| LC-34 | 🟠 | MÉDIA | `panes/service.py:169` | **✅ Resolvido (etapa 6):** Todos atribuem a qualquer militar ativo, ao criar e depois. [Registro](resolvidos/modulo_panes/LC-34_atribuir_responsavel.md). *Antes:* Ao criar uma pane, qualquer perfil pode atribuí-la a terceiros, o que a rota `POST /panes/{id}/responsaveis` (`panes/router.py:427-432`) proíbe ao mantenedor. Não verifica se o usuário está ativo |
| LC-35 | 🟠 | MÉDIA | `aeronaves/service.py:52-93,145` | **✅ Resolvido (etapa 3):** Escolha manual respeitada, inspeção trava a situação e a reativação recalcula. [Registro](resolvidos/modulo_aeronaves/LC-35_situacao_da_aeronave.md). *Antes:* A reativação não recalcula o status por panes e inspeções; a edição aceita status manual contra a RN-15 |
| LC-36 | 🟠 | MÉDIA | `panes/router.py:142-143` | **✅ Resolvido (etapa 6):** Exportação, detalhes, filtros e código no horário da unidade. [Registro](resolvidos/modulo_panes/LC-36_horarios_da_exportacao.md). *Antes:* Exportação com horários em UTC, 3 h adiantados |
| LC-37 | 🟠 | MÉDIA | `panes_lista.js:32`, `inspecoes.js` | **✅ Resolvido (etapas 6 e 7):** Listas de panes e de inspeções paginadas, com o total. [Registro](resolvidos/modulo_panes/LC-37_lista_paginada.md). *Antes:* A lista para em 50 registros, sem paginação nem aviso |
| LC-38 | 🟠 | BAIXA | `dashboard.js:113` | **✅ Resolvido (etapa 6):** O endereço abre o formulário; o botão do Dashboard segue oculto. [Registro](resolvidos/modulo_panes/LC-38_atalho_registrar_pane.md). *Antes:* "Registrar pane" abre `/panes?action=new`, mas a página ignora o parâmetro e só mostra a lista |
| LC-39 | 🟠 | BAIXA | `panes/service.py` (edição) | **✅ Resolvido (etapa 6):** A edição retira o sistema ATA. [Registro](resolvidos/modulo_panes/LC-39_retirar_sistema_ata.md). *Antes:* Não é possível remover o sistema ATA de uma pane |
| LC-40 | 🟠 | BAIXA | `panes/schemas.py:95,154` | **✅ Resolvido (etapa 6):** Campo retirado do pedido; vale a função do cadastro. [Registro](resolvidos/modulo_panes/LC-40_papel_do_responsavel.md). *Antes:* `papel` é obrigatório, mas ignorado |
| LC-41 | 🟠 | BAIXA | `aeronaves/service.py:197` | **✅ Resolvido (etapa 3):** A API diz qual campo está vazio, e a tela mostra o motivo. [Registro](resolvidos/modulo_aeronaves/LC-41_mensagem_campo_vazio.md). *Antes:* Campo obrigatório nulo gera a mensagem falsa "já cadastrados" |
| LC-42 | 🟠 | BAIXA | `panes`, `publicacoes` | **✅ Resolvido (etapa 6):** Código e comentários só com SQLite. [Registro](resolvidos/modulo_panes/LC-42_comentarios_postgresql.md). *Antes:* Comentários citam PostgreSQL como destino, contra a RN-14 |

## 7. Equipamentos e inventário

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-43 | 🔴 | MÉDIA | `equipamentos/service.py:873` | **✅ Resolvido (etapa 4):** Quem instalou e quem removeu ficam registrados separadamente. [Registro](resolvidos/modulo_inventario/LC-43_quem_instalou_e_quem_removeu.md). *Antes:* A remoção troca o autor da instalação por quem removeu: perde-se quem instalou. Na remoção por ajuste ou transferência, quem removeu não é registrado |
| LC-44 | 🔴 | MÉDIA | `equipamentos/service.py:860` | **✅ Resolvido (etapa 4):** Remoção anterior à instalação ou repetida é recusada, com o motivo. [Registro](resolvidos/modulo_inventario/LC-44_data_da_remocao.md). *Antes:* Aceita remoção com data anterior à instalação e remoção repetida |
| LC-45 | 🟠 | MÉDIA | `inventario.js:298-302` | **✅ Resolvido (etapa 4):** Inventário respeita a ordem definida em Configurações. [Registro](resolvidos/modulo_inventario/LC-45_ordem_de_exibicao.md). *Antes:* A tela reordena por sistema e nome, anulando `ordem_exibicao` (entregue em `071c51c`). No mobile a ordem é respeitada |
| LC-46 | 🟠 | MÉDIA | `service.py:287,675,820,850` | **✅ Resolvido (etapa 4):** Confere P/N e posição ativa; cada erro tem sua mensagem. [Registro](resolvidos/modulo_inventario/LC-46_mensagens_de_instalacao.md). *Antes:* Qualquer erro de integridade vira "conflito de slot ou S/N"; `instalar_item` não confere PN compatível nem slot ativo |
| LC-47 | 🟠 | MÉDIA | `dashboard/service.py:402` | **✅ Resolvido (etapa 4):** Só posições ativas entram na conta de slots vazios. [Registro](resolvidos/modulo_inventario/LC-47_slots_vazios.md). *Antes:* `total_slots` conta slots inativos e infla "slots vazios" no mobile |
| LC-48 | 🟠 | BAIXA | `configuracoes_inventario.js` (`nomePn`) | **✅ Resolvido (etapa 4):** P/N aparece na lista de slots desde a primeira abertura. [Registro](resolvidos/modulo_inventario/LC-48_pn_na_lista_de_slots.md). *Antes:* A coluna P/N mostra "---" até o formulário ser aberto uma vez |
| LC-49 | 🟠 | BAIXA | `service.py:1171` | **✅ Resolvido (etapa 4):** Proteção mantida; a mensagem explica o motivo e o caminho. [Registro](resolvidos/modulo_inventario/LC-49_exclusao_de_item.md). *Antes:* Item de PN com controles de vencimento nunca pode ser excluído |
| LC-50 | 🟠 | BAIXA | schemas e router | **✅ Resolvido (etapa 4):** Texto vazio recusado, campos opcionais podem ser limpos e histórico com teto. [Registro](resolvidos/modulo_inventario/LC-50_campos_vazios_no_cadastro.md). *Antes:* Slot, PN e S/N aceitam texto vazio; `ordem_exibicao` e `descricao` não podem ser limpos; histórico sem teto em `limit` |
| LC-51 | 🟠 | BAIXA | `inventario.js` | **✅ Resolvido (etapa 4):** Filtro faz um pedido só, sem resultado atrasado; erro de remoção mostra o motivo. [Registro](resolvidos/modulo_inventario/LC-51_filtro_e_erro_de_remocao.md). *Antes:* Filtro sem espera nem descarte de resposta atrasada; erro de remoção esconde a causa |
| LC-52 | 🟠 | BAIXA | `models.py:78`, `service.py:383` | **✅ Resolvido (etapa 4):** Comentários corrigidos. [Registro](resolvidos/modulo_inventario/LC-52_comentarios_desatualizados.md). *Antes:* Comentários citam função inexistente e etapa já entregue |

## 8. Vencimentos

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-53 | 🟠 | MÉDIA | `vencimentos/service.py:399-401` | **✅ Resolvido (etapa 5):** Posição inativa sai da matriz, dos PDFs e das contas. [Registro](resolvidos/modulo_vencimentos/LC-53_posicao_inativa_na_matriz.md). *Antes:* Slot inativado continua na matriz e deixa a aeronave "INCOMPLETA" |
| LC-54 | 🟠 | MÉDIA | `service.py:386` | **✅ Resolvido (etapa 5):** O cabeçalho da matriz soma os controles de P/Ns com o mesmo nome. [Registro](resolvidos/modulo_vencimentos/LC-54_nomes_genericos_repetidos.md). *Antes:* Dois PNs com o mesmo nome genérico se sobrescrevem na matriz |
| LC-55 | 🟠 | MÉDIA | `schemas.py:144-146` | **✅ Resolvido (etapa 5):** Dias de 1 a 365, somados ao prazo já estendido; cancelar volta à anterior. [Registro](resolvidos/modulo_vencimentos/LC-55_prorrogacao.md). *Antes:* Prorrogação aceita zero ou número negativo de dias |
| LC-56 | 🟠 | MÉDIA | `vencimentos_mobile.js` | **✅ Resolvido (etapa 13):** Item prorrogado mostra a data nova e a original. [Registro](resolvidos/modulo_vencimentos/LC-56_data_prorrogada_no_celular.md). Item prorrogado mostra a data original, não a nova |
| LC-57 | 🟠 | MÉDIA | `seed_vencimentos.py` | **✅ Resolvido (etapa 5):** A carga inicial usa o P/N que existe. [Registro](resolvidos/modulo_vencimentos/LC-57_pn_do_mdp_na_carga.md). *Antes:* A regra do MDP aponta para o PN `MA902B-02`; o seed de modelos cria `MA902B-01`, e a regra nunca nasce |
| LC-58 | 🟠 | BAIXA | `service.py:262,358,58` | **✅ Resolvido (etapa 5):** Consulta por item considera a prorrogação; código sem espaços; bloqueio de exclusão mantido. [Registro](resolvidos/modulo_vencimentos/LC-58_consulta_por_item_e_codigo.md). *Antes:* Regra não pode ser removida depois que há item; consulta por item ignora prorrogação; nome do tipo sem limpeza de espaços |
| LC-59 | 🟠 | BAIXA | `router.py:180` | **✅ Resolvido (etapa 5):** A rota da matriz declara o formato da resposta. [Registro](resolvidos/modulo_vencimentos/LC-59_formato_da_matriz.md). *Antes:* `/matriz` sem `response_model`; `MatrizVencimentosOut` sem uso |

**Decisões do responsável (22/12/2026):** a segunda prorrogação soma ao prazo já estendido. Aeronave só com itens prorrogados aparece como OK, com aviso faltando 7 dias. Mudar a periodicidade não será tratado, porque o ciclo definido não costuma mudar.

## 9. Inspeções e PDFs

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-60 | 🔴 | MÉDIA | `pdf_service.py:247,294,302` | **✅ Resolvido (etapa 7):** Texto tratado nos dois PDFs; textos longos continuam na página seguinte. [Registro](resolvidos/modulo_inspecoes/LC-60_texto_digitado_no_pdf.md). *Antes:* Texto digitado entra no PDF sem escape. Uma tag mal fechada, como `<b>`, impede gerar a Ordem de Inspeção (erro 500), e `<img src>` faz o servidor tentar abrir o arquivo indicado. Um `<` isolado funciona. Os mesmos textos não afetaram o Checklist |
| LC-61 | 🟠 | MÉDIA | `inspecoes/router.py:298`, `service.py:36,392` | **✅ Resolvido (etapa 7):** Exportação traz todas as inspeções do filtro. [Registro](resolvidos/modulo_inspecoes/LC-61_exportacao_cortada.md). *Antes:* A exportação pede 1000 linhas, mas o serviço corta em 200, sem aviso |
| LC-62 | 🟠 | MÉDIA | `service.py:444` | **✅ Resolvido (etapa 7):** Tarefa desativada não entra; tipo sem tarefas só avisa. [Registro](resolvidos/modulo_inspecoes/LC-62_tarefa_desativada_e_tipo_sem_tarefas.md). *Antes:* A abertura inclui tarefa de catálogo desativada; tipo sem tarefas entra sem aviso |
| LC-63 | 🟠 | MÉDIA | conclusão e cancelamento | **✅ Resolvido (etapa 7):** A aeronave estocada volta a estocada ao fim da inspeção. [Registro](resolvidos/modulo_inspecoes/LC-63_aeronave_estocada.md). *Antes:* Aeronave ESTOCADA volta como DISPONIVEL |
| LC-64 | 🟠 | MÉDIA | `service.py:769,663-677` | **✅ Resolvido (etapa 7):** Autor e data do cancelamento, campo "Executado por" e registro de quem lançou. [Registro](resolvidos/modulo_inspecoes/LC-64_autoria_do_cancelamento_e_do_lancamento.md). *Antes:* O cancelamento não registra autor nem data; qualquer usuário pode lançar tarefa em nome de outro, sem registro de quem lançou |
| LC-65 | 🟠 | BAIXA | `pdf_service.py:297,304` | **✅ Resolvido (etapa 7):** Nome na falta do trigrama, horário local, ordem do Inventário e colunas com o nome certo. [Registro](resolvidos/modulo_inspecoes/LC-65_pdf_trigrama_horario_e_ordem.md). *Antes:* Trigrama ausente imprime "None"; datas em UTC; inventário sem ordem definida |
| LC-66 | 🟠 | BAIXA | `inspecoes.js` (DPE) | **✅ Resolvido (etapa 7):** Aviso visível abaixo do campo DPE. [Registro](resolvidos/modulo_inspecoes/LC-66_aviso_sem_duracao.md). *Antes:* O aviso "Sem duração cadastrada" vai para um campo de data, que o descarta: o usuário não o vê |
| LC-67 | 🟠 | BAIXA | `inspecao_detalhe.js` | **✅ Resolvido (etapa 7):** A confirmação segue a RN-15, e o aviso informa a situação da aeronave. [Registro](resolvidos/modulo_inspecoes/LC-67_texto_da_confirmacao.md). *Antes:* A confirmação promete retorno a DISPONIVEL, mas a RN-15 é quem decide |
| LC-68 | 🟠 | BAIXA | `templates/inspecoes.html` | **✅ Resolvido (etapa 7):** Arquivo removido. [Registro](resolvidos/modulo_inspecoes/LC-68_template_sem_rota.md). *Antes:* Template antigo "EM IMPLEMENTAÇÃO", sem rota; a página real é `inspecoes/lista.html` |

## 10. Calendário

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-69 | 🟠 | MÉDIA | `calendario/service.py` | **✅ Resolvido (etapa 9):** Data sem fuso vale como hora da unidade; campo obrigatório vazio é recusado com mensagem. [Registro](resolvidos/modulo_calendario/LC-69_data_vazia_ou_sem_fuso.md). *Antes:* Atualizar evento com data nula ou sem fuso gera erro 500 |
| LC-70 | 🟠 | BAIXA | `calendario.js` | **✅ Resolvido (etapa 9):** Dias vizinhos preenchidos, visão anual correta e falhas avisadas sem perder o que foi digitado. [Registro](resolvidos/modulo_calendario/LC-70_grade_e_erros.md). *Antes:* Dias vizinhos do mês vêm vazios; só 4 eventos por dia, sem indicar que há mais; a visão anual ignora evento que atravessa um mês inteiro; salvar e excluir sem tratamento de erro |
| LC-71 | 🟠 | BAIXA | `calendario.html`, `base.html`, `calendario/service.py`, seed | **✅ Resolvido (etapa 9):** Acentuação corrigida na tela, nas mensagens e nos tipos gravados; teste impede caracteres corrompidos. [Registro](resolvidos/modulo_calendario/LC-71_acentuacao.md). *Antes:* Textos sem acento ("Calendario", "Inspecoes", "Proximo", "Mes", "Ferias") e caracteres corrompidos |

## 11. Encarregado e pedidos

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-72 | 🔴 | MÉDIA | `encarregado/service.py:170` | **✅ Resolvido (etapa 8):** O cartão mostra o serial que saiu, mesmo em trocas no mesmo dia. [Registro](resolvidos/modulo_encarregado/LC-72_serial_que_saiu.md). *Antes:* Troca feita no mesmo dia mostra "— → SN novo", sem o serial que saiu. No dia seguinte funciona |
| LC-73 | 🟠 | MÉDIA | `encarregado/service.py` | **✅ Resolvido (etapa 8):** Item fica até a ciência; total real, aviso de corte e botão "Dar ciência em todos". [Registro](resolvidos/modulo_encarregado/LC-73_itens_escondidos.md). *Antes:* Acima de 100 itens por categoria, corta sem aviso; itens somem após 90 dias mesmo sem ciência |
| LC-74 | 🟠 | BAIXA | `encarregado/service.py` | **✅ Resolvido (etapa 8):** A ciência só é aceita para alteração que existe e está na lista. [Registro](resolvidos/modulo_encarregado/LC-74_ciencia_sem_registro.md). *Antes:* `dar_ciencia` não confere se o registro existe nem se o evento combina com a categoria |
| LC-75 | 🟠 | BAIXA | `pedidos` | **✅ Resolvido (etapa 8):** Textos validados, aviso de aeronave inativa, observação apagável e autoria da exclusão. [Registro](resolvidos/modulo_pedidos/LC-75_validacao_e_autoria.md). *Antes:* Aceita campos só com espaços e aeronave INATIVA; `observacao` não pode ser limpa; exclusão e restauração sem autor; datas em UTC |
| LC-76 | 🟠 | BAIXA | `pedidos.js` (`atualizarTudo`) | **✅ Resolvido (etapa 8):** A paginação usa o total da própria lista e ignora respostas atrasadas. [Registro](resolvidos/modulo_pedidos/LC-76_paginacao.md). *Antes:* Se a lista chegar antes do resumo, a paginação usa o total antigo |

## 12. Publicações

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-77 | 🟠 | MÉDIA | `publicar.py` | **✅ Resolvido (etapa 10):** Toda falha encerra a operação e mostra o motivo. [Registro](resolvidos/modulo_publicacoes/LC-77_falha_deixava_o_envio_preso.md). *Antes:* Falha no inventário, na indexação ou no snapshot encerra o processo e deixa o job em PROCESSANDO para sempre, sem mensagem |
| LC-78 | 🔴 | MÉDIA | `publicar.py`, `models.py` | **✅ Resolvido (etapa 10):** MD5 conferido por arquivo; revisão guardada pode ser apagada. [Registro](resolvidos/modulo_publicacoes/LC-78_copia_e_hash_nao_gravados.md). *Antes:* `snapshot_key` e `hash_sha256` nunca são gravados; excluir a edição não apaga o snapshot |
| LC-79 | 🟠 | MÉDIA | `publicacoes/service.py:391-401` | **✅ Resolvido (etapa 10):** Botão "Voltar a esta revisão" repõe o manual guardado. [Registro](resolvidos/modulo_publicacoes/LC-79_edicao_arquivada_nao_voltava.md). *Antes:* Edição ARQUIVADA não pode ser reativada; a mensagem manda republicar, mas republicar devolve a mesma linha arquivada |
| LC-80 | 🟠 | MÉDIA | `service.py:1302` | **✅ Resolvido (etapa 10):** Cada parte recebida renova o prazo do envio. [Registro](resolvidos/modulo_publicacoes/LC-80_limpeza_derrubava_envio_ativo.md). *Antes:* A limpeza derruba envio ativo há mais de 60 min quando outro usuário inicia um novo, pois o envio de partes não atualiza `updated_at` |
| LC-81 | 🔴 | MÉDIA | `router.py:464` | **✅ Resolvido (etapa 10):** Sem registro de consulta; tabela removida. [Registro](resolvidos/modulo_publicacoes/LC-81_acesso_contado_por_parte.md). *Antes:* Cada pedido parcial do mesmo PDF grava uma linha de acesso (3 pedidos, 3 linhas). Como o PDF.js lê em partes, a auditoria pode ficar inflada |
| LC-82 | 🟠 | MÉDIA | `router.py:544-576`, `service.py:252-254` | **✅ Resolvido (etapa 10):** Retirar só move o manual; apagar vale para o guardado. [Registro](resolvidos/modulo_publicacoes/LC-82_exclusao_antes_de_confirmar.md). *Antes:* A exclusão apaga arquivos antes do commit; excluir a VIGENTE faz a busca cair no índice legado |
| LC-83 | 🟠 | MÉDIA | cancelamento | **✅ Resolvido (etapa 10):** Cancelar só vale durante o envio e limpa os temporários. [Registro](resolvidos/modulo_publicacoes/LC-83_cancelar_encerrava_processo_errado.md). *Antes:* Cancelar em PROCESSANDO encerra o PID gravado sem conferir se ainda é o processo certo; não limpa ZIP nem staging |
| LC-84 | 🟠 | MÉDIA | `configuracoes_publicacoes.js` | **✅ Resolvido (etapa 10):** A situação vem do servidor, igual em todas as abas. [Registro](resolvidos/modulo_publicacoes/LC-84_envio_em_outra_aba.md). *Antes:* Envio ativo em outra aba aparece como "Envio interrompido"; ETag ausente vira valor inventado e a conclusão falha com erro obscuro |
| LC-85 | 🟠 | MÉDIA | avulsas | **✅ Resolvido (etapa 10):** Dados conferidos, aplicabilidade visível e editável, um só anexo principal. [Registro](resolvidos/modulo_publicacoes/LC-85_publicacoes_avulsas.md). *Antes:* Aeronave inexistente ou repetida dá 500; `aplicabilidade` nunca é exibida nem editável; aceita substituir por si mesma; permite vários anexos principais |
| LC-86 | 🟠 | BAIXA | `search.py:183` | **✅ Resolvido (etapa 10):** Aviso com o que fazer, e "Verificar acervo" refaz o índice. [Registro](resolvidos/modulo_publicacoes/LC-86_indice_corrompido.md). *Antes:* Índice corrompido gera 500 |
| LC-87 | 🟠 | BAIXA | `router.py:995-1014` | **✅ Resolvido (etapa 10):** Só aceita partes de um envio aberto e aprovado. [Registro](resolvidos/modulo_publicacoes/LC-87_parte_sem_conferir_o_envio.md). *Antes:* `local-parte` não confere job nem status |
| LC-88 | 🟠 | BAIXA | `publicacoes_explorador.js` | **✅ Resolvido (etapa 10):** A trilha é montada a partir do próprio documento. [Registro](resolvidos/modulo_publicacoes/LC-88_trilha_e_arvore_erradas.md). *Antes:* Abrir documento pela busca deixa a trilha e a árvore no lugar errado; ordenar não atualiza a árvore |
| LC-89 | 🟠 | BAIXA | `service.py:1001` | **✅ Resolvido (etapa 10):** A pane mostra todos os procedimentos do ATA, com o total. [Registro](resolvidos/modulo_publicacoes/LC-89_fim_cortado_em_20.md). *Antes:* Resultados do FIM por ATA param em 20, sem aviso |
| LC-90 | ⚪ | BAIXA | `publicacoes_viewer.js` | **✅ Resolvido (etapa 10):** Visualizador oficial do PDF.js no lugar do antigo. [Registro](resolvidos/modulo_publicacoes/LC-90_clique_perdido.md). *Antes:* Clique durante o desenho da página é descartado |
| LC-91 | 🟠 | BAIXA | `indexar.py`, `merge_data.py`, `catalog.py` | **✅ Resolvido (etapa 10):** Uma fonte só; pasta sem PDF não vira manual; qualquer FIM serve. [Registro](resolvidos/modulo_publicacoes/LC-91_indice_e_banco_fora_de_sincronia.md). *Antes:* Índice gravado antes da transação do banco; relatório de mesclagem dentro do acervo vira "manual"; nome `FIM1741` fixo |
| LC-92 | 🟠 | BAIXA | `mobile/publicacoes.html` | **✅ Resolvido (etapa 13):** No celular, volta para a Linha de Voo no lugar do cabeçalho. [Registro](resolvidos/modulo_publicacoes/LC-92_manuais_no_celular.md). Os links de manual levam a páginas do layout desktop |

A divergência de schema em `publicacoes_upload_jobs` já está em `modulo_publicacoes/divergencia_schema_upload_jobs.md`.

## 13. Pontos que atravessam o sistema

| ID | Marca | Sev. | Problema |
|---|---|---|---|
| LC-93 | 🟠 | MÉDIA | **✅ Resolvido (etapas 1 a 9):** Base única de fuso (ADR-005), adotada em todos os módulos. [Registro](resolvidos/core_infra/LC-93_fuso_horario.md). *Antes:* **Fuso horário.** Datas padrão em UTC em `vencimentos.js`, `inventario.js` e `inspecoes.js`: após as 21h de Brasília, a tela sugere o dia seguinte. O mobile está correto. No servidor, o ano do código da pane, "resolvidas no mês" e `data_pedido` também usam UTC. Relacionado ao RISCO-06 do revisor, aberto |
| LC-94 | 🟠 | MÉDIA | **✅ Resolvido (etapas 1 a 10):** Todas as buscas em uso ignoram acento e maiúsculas. [Registro](resolvidos/core_infra/LC-94_busca_com_acento.md). *Antes:* **Busca com acento.** No SQLite, `ilike` e `lower` só tratam letras sem acento: "ELÉTRICO" não encontra "elétrico" |
| LC-95 | 🟠 | MÉDIA | **✅ Resolvido (etapa 13):** Estocada tem contador e filtro próprios. [Registro](resolvidos/modulo_aeronaves/LC-95_estocada_no_celular.md). **Frota mobile.** Aeronave ESTOCADA é contada como "Disponível" (`frota_mobile.js`) |
| LC-96 | 🟠 | MÉDIA | **✅ Resolvido (etapa 1):** Cache do celular passou a ser usado só sem conexão. [Registro](resolvidos/core_infra/LC-96_cache_do_celular.md). *Antes:* **Cache do PWA.** `sw.js` usa cache primeiro, com versão manual `v3`, não incrementada nas últimas mudanças: o celular pode manter telas antigas |
| LC-97 | 🟠 | BAIXA | **✅ Resolvido (etapa 1):** Service Worker limitado a `/m/`, com remoção do registro antigo. [Registro](resolvidos/core_infra/LC-97_alcance_do_service_worker.md). *Antes:* **Alcance do Service Worker.** Registrado sem `scope`, controla também o desktop |
| LC-98 | 🟠 | BAIXA | **✅ Resolvido (etapa 11):** Sem mensagens de depuração, aviso em português e janela sem ação repetida. [Registro](resolvidos/core_infra/LC-98_restos_de_desenvolvimento.md). *Antes:* **Restos de desenvolvimento.** `console.log` em `removerRegra`, mensagem em inglês "Part Number updated successfully!", ouvinte acumulado em `openModalEditarTipo` |

## 14. Scripts e arquivos

| ID | Marca | Sev. | Onde | Problema |
|---|---|---|---|---|
| LC-99 | 🟠 | ALTA | `maintenance/cleanup_production.py` | **✅ Resolvido (etapa 0):** movido para `docs/legacy/scripts/`, com trava. [Registro](resolvidos/core_infra/LC-99_cleanup_production.md). *Antes:* Diz limpar dados "de teste", mas apaga **todas** as panes, inspeções e itens. Não execute |
| LC-100 | 🟠 | MÉDIA | `maintenance/reset_admin.py:41-54` | **✅ Resolvido (etapa 2):** Script pede a conta e a senha, desfaz o bloqueio e encerra as sessões. [Registro](resolvidos/modulo_auth/LC-100_reset_admin.md). *Antes:* Com mais de um administrador, falha ou pode redefinir a conta errada; não limpa bloqueio nem revoga sessões |
| LC-101 | 🟠 | MÉDIA | `maintenance/limpar_dados_producao.py` | **✅ Resolvido (etapa 11):** Apaga só panes e inspeções, com cópia do banco e confirmação. [Registro](resolvidos/core_infra/LC-101_limpeza_dos_dados_de_teste.md). *Antes:* Muda ESTOCADA para DISPONIVEL, apaga também catálogo e modelos de inspeção, e deixa arquivos órfãos |
| LC-102 | 🟠 | MÉDIA | `sync_slots_from_md.py`, `generate_mapping.py`, `force_sync_slots.py` | **✅ Resolvido (etapa 4):** Três scripts aposentados, com trava contra execução. [Registro](resolvidos/modulo_inventario/LC-102_scripts_de_slots.md). *Antes:* Dependem de arquivos que não existem nesses caminhos, gravam nulo em coluna obrigatória e usam PNs diferentes do seed |
| LC-103 | 🟠 | BAIXA | seeds | **✅ Resolvido (etapa 11):** A carga só cria o que falta; recriar o banco pede confirmação. [Registro](resolvidos/core_infra/LC-103_repetir_a_carga_inicial.md). *Antes:* `seed_panes` duplica se repetido; `seed_inventario` cria itens sem controles; `seed_calendario` sobrescreve personalizações; dois seeds confirmam no meio da transação |
| LC-104 | 🟠 | BAIXA | `gerar_pdf_checklist_*.py` | **✅ Resolvido (etapa 11):** Os PDFs saem em `docs/legacy/`. [Registro](resolvidos/core_infra/LC-104_geradores_de_checklist.md). *Antes:* Gravam em `docs/`, mas os PDFs estão em `docs/legacy/` |
| LC-105 | 🟠 | BAIXA | raiz | **✅ Resolvido (etapa 11):** Sobras removidas do repositório. [Registro](resolvidos/core_infra/LC-105_sobras_na_raiz.md). *Antes:* `templates/panes/lista.html`, `scratch/`, `migration_log.txt` e `INICIO.MD` são sobras; o último descreve uma camada `repositories/` que não existe |

---

## 15. Complementos da revisão dos documentos

### LC-106 · Credenciais em texto claro dentro de documentos versionados 🔴
- **✅ Resolvido (24/12/2026, etapa 11):** valores mascarados nos cinco documentos, chaves do R2 trocadas e nenhuma das três senhas em uso. Ficou a limpeza do histórico do Git para antes do lançamento final. [Registro](resolvidos/core_infra/LC-106_credenciais_em_documentos.md).
- **Onde:** `docs/relatorio_seguranca.md` (SEC-01 e SEC-03) e quatro arquivos antigos: `docs/legacy/IMPLEMENTATION_PLAN.md` e, em `docs/legacy/auditorias_antigas/`, `PROGRESS_2026_04_20.md`, `RELATORIO_COMPLETO.MD` e `relatorio_completo_implementacao.md`.
- **O que acontece:** o relatório que denuncia o vazamento reproduz os valores: identificador e chaves do Cloudflare R2 e uma senha de administrador. A senha também aparece nos arquivos antigos.
- **Situação:** o próprio checklist mantém desmarcadas a troca das chaves do R2 e a limpeza do histórico do Git.
- **Severidade:** ALTA. Mascarar o texto não basta, porque os valores continuam no histórico.
- **Sugestão, nesta ordem:** revogar as chaves no painel da Cloudflare; confirmar que nenhuma conta usa aquela senha; mascarar os valores nos cinco arquivos; por fim, avaliar a limpeza do histórico.
- Os valores não foram copiados para este documento, e os arquivos não foram alterados.

### LC-107 · Tela de vencimentos não reconhece posição sem equipamento 🟠
- **✅ Resolvido (22/12/2026, etapa 5):** Um só nome, `DESINSTALADO`, na API e nas telas. [Registro](resolvidos/modulo_vencimentos/LC-107_posicao_sem_equipamento.md).
- **Onde:** `app/modules/vencimentos/service.py:478` devolve `DESINSTALADO`; `app/web/static/js/vencimentos.js:208, 292, 297, 357, 507` procura `FALTANTE`.
- **Impacto:** MÉDIA. No desktop, a posição vazia conta como "pendente", o contador de incompletos fica sempre em 0 e o texto "NÃO INSTALADO" nunca aparece. O mobile usa o nome certo.
- **Sugestão:** adotar um só nome nos dois lados.

### LC-108 · Permissões da API diferentes da matriz de RBAC 🟠
- **✅ Resolvido (22/12/2026, etapas 3, 4 e 7):** As quatro divergências foram decididas pelo responsável. [Registro](resolvidos/core_infra/LC-108_permissoes_por_perfil.md).

A matriz anterior de `docs/architecture/RBAC.md` descrevia a intenção; o código faz outra coisa em quatro pontos. O documento agora mostra o comportamento real.

| Ação | Regra documentada antes | O que a API faz |
|---|---|---|
| Ativar ou inativar aeronave | Inspetor pode | Só Encarregado e Administrador. **Decidido em 22/12/2026: fica assim** |
| Ajustar número de série no inventário | Mantenedor pode | **Decidido em 22/12/2026: o Mantenedor pode,** inclusive transferir de outra aeronave. Corrigido na etapa 4 |
| Executar tarefa do checklist | Inspetor **não** pode | Qualquer usuário autenticado. **Decidido em 22/12/2026: fica assim** |
| Gerenciar tipos e catálogo de inspeção | Só Administrador | Encarregado e Administrador, mas a tela só abre para o Administrador. **Decidido em 22/12/2026: fica assim** |

No terceiro ponto, o responsável preferiu a praticidade, porque o efetivo é reduzido. O nome de quem executou fica registrado.

### LC-109 · Não é possível instalar equipamento pelo celular 🟠
- **✅ Resolvido (28/12/2026, etapa 13):** Oferece todo item sem instalação ativa. [Registro](resolvidos/modulo_inventario/LC-109_instalar_pelo_celular.md).
- **Onde:** `app/modules/equipamentos/service.py:820-877`; `app/web/static/js/mobile/inventario_mobile.js:133`
- **O que acontece:** a tela do celular só oferece itens com status `ESTOQUE`, mas instalar e remover nunca mudam o status do item. Um item retirado continua `ATIVO`.
- **Observado no banco local, em leitura:** os 726 itens estão `ATIVO`; nenhum está em `ESTOQUE`. A lista fica sempre vazia.
- **Impacto:** MÉDIA. A tela orienta a pedir cadastro de um número de série que já existe. No desktop, o ajuste de inventário funciona.
- **Sugestão:** considerar em estoque o item sem instalação ativa, como o módulo do encarregado já faz, ou atualizar o status nas duas operações.

### LC-110 · Indisponibilidades do efetivo sem tela 🟠
- **✅ Resolvido (22/12/2026, etapas 2 e 6):** Indisponibilidades só no Calendário, visíveis no Efetivo, no Dashboard e ao atribuir panes. [Registro](resolvidos/modulo_auth/LC-110_indisponibilidades_no_calendario.md).
- **Onde:** rotas de `/efetivo`; nenhum arquivo de `app/web` as utiliza.
- **Impacto:** BAIXA. O controle existe só pela API, e a tabela está vazia no banco local. Na prática, férias e dispensas são lançadas no Calendário.
- **Sugestão:** decidir se o Calendário substitui esse recurso ou se falta criar a tela.

### LC-111 · Execução com data retroativa é recusada 🟠
- **✅ Resolvido (22/12/2026, etapa 5):** Data anterior aceita com confirmação e motivo, para quem registra execução. [Registro](resolvidos/modulo_vencimentos/LC-111_data_retroativa.md).
- **Origem:** pedido do responsável em 22/12/2026, na validação da etapa 2. Não veio da leitura do código.
- **Onde:** `vencimentos/service.py`, `registrar_execucao`; janela "Registrar Execução" em `vencimentos.html` e `vencimentos.js`.
- **Necessidade:** o prazo da bateria conta da fabricação, e não da instalação. Uma bateria de 5 anos fabricada em ago/2024 é lançada com a data de 31/08/2024, mesmo que instalada em 22/12/2026.
- **Situação:** o sistema recusa data anterior à última execução do mesmo controle. A trava foi proposital, contra erro de digitação (`achados_vencimentos.md`). Atrapalha ao corrigir uma data errada ou ao instalar bateria mais antiga que o último lançamento.
- **Impacto:** MÉDIA. Até a correção, lançar direto a data da bateria, e não a da instalação.
- **Sugestão:** trocar a recusa por confirmação, com o novo vencimento à vista e motivo obrigatório. O histórico já guarda quem lançou e o dia real. Só o controle escolhido muda.

### LC-112 · Vencimentos não aparecem no Calendário 🟠
- **✅ Resolvido (22/12/2026, etapa 5):** Vencimentos aparecem no Calendário e no Dashboard, agrupados por aeronave e dia. [Registro](resolvidos/modulo_vencimentos/LC-112_vencimentos_no_calendario.md).
- **Origem:** pedido do responsável em 22/12/2026, nas decisões da etapa 5. Não veio da leitura do código.
- **Necessidade:** ver no Calendário, e por ele no Dashboard, o dia em que os itens vencem.

### LC-114 · Gravação recusada com duas abas abertas 🔴
- **✅ Resolvido (23/12/2026, etapa 9):** A tela renova o token e repete a gravação uma vez; a proteção não muda. [Registro](resolvidos/core_infra/LC-114_gravar_com_duas_abas.md).
- **Origem:** encontrado na etapa 8, no teste das telas. Não veio da leitura do código.
- **Onde:** `app.js`, `apiFetch`. Vale para todas as telas do computador.
- **O que acontece:** o cookie CSRF é comum às abas, mas cada página guarda o seu token. Depois que outra aba abre uma página, a gravação na primeira falha com "Erro de segurança (CSRF). Recarregue a página", e repetir não resolve. Reproduzido no Chrome.
- **Impacto:** MÉDIA. Recarregar a página perde o que estava digitado.
- **Sugestão:** buscar um token novo e repetir uma vez, como `postSessao` já faz desde o LC-28. A proteção não muda.

### LC-113 · Explorador de Publicações não troca de documento 🔴
- **✅ Resolvido (23/12/2026, etapa 10):** Cada documento abre na própria página. [Registro](resolvidos/modulo_publicacoes/LC-113_trocar_de_documento.md).
- **Origem:** encontrado na etapa 6, ao reaproveitar o PDF.js nas panes. Não veio da leitura do código.
- **Onde:** `publicacoes_viewer.js:463`, e também `:439` e `:501`.
- **O que acontece:** o código chama `documento.destroy()`, que não existe mais na versão instalada do PDF.js (6.2.108). Conferido no Chrome: a função é `undefined`. Pela leitura, abrir um segundo PDF no explorador gera erro antes da troca. O primeiro abre.
- **Impacto:** MÉDIA. Até a correção, recarregar a página para abrir outro documento.
- **Sugestão:** guardar a tarefa de carga e chamar `destroy()` nela, como em `pdf_anexo.js`.

### LC-115 · Banco novo não pode ser criado pelas migrations 🔴
- **✅ Resolvido (23/12/2026, etapa 11):** Banco novo volta a ser criado; teste automático impede que se repita. [Registro](resolvidos/core_infra/LC-115_banco_novo_pelas_migrations.md).
- **Origem:** encontrado na etapa 11, ao criar um banco do zero. Uma migration de maio apagava as tabelas do Calendário, e a da etapa 9 passou a depender delas.
- **Impacto:** ALTA para uma instalação nova. Bancos existentes não são afetados.

### LC-116 · Mensagens de Inspeções sem acento 🔴
- **✅ Resolvido (23/12/2026, etapa 11):** Acentuação corrigida; um teste confere as mensagens de todos os módulos. [Registro](resolvidos/modulo_inspecoes/LC-116_mensagens_sem_acento.md).
- **Origem:** RV-02 da [revisão dos achados](revisao_dos_achados_2026-12-23.md).
- **Impacto:** BAIXA.

### LC-117 · Campo obrigatório só com espaços 🔴
- **✅ Resolvido (23/12/2026, etapa 11):** Uma regra única recusa o campo em branco. [Registro](resolvidos/core_infra/LC-117_campo_so_com_espacos.md).
- **Origem:** RV-03 da [revisão dos achados](revisao_dos_achados_2026-12-23.md).
- **Impacto:** BAIXA.

### LC-118 · Login pedido fora de hora ao trocar de página 🔴
- **✅ Resolvido (24/12/2026, etapa 11):** Conexão cortada não encerra mais a sessão. [Registro](resolvidos/core_infra/LC-118_login_fora_de_hora.md).
- **Origem:** RV-06 da [revisão dos achados](revisao_dos_achados_2026-12-23.md).
- **Impacto:** MÉDIA.

### LC-119 · Foto de celular recusada pelo tamanho 🟠
- **✅ Resolvido (29/12/2026, etapa 13):** Aceita até 5 MB, comprime de verdade e avisa quando passa. [Registro](resolvidos/modulo_panes/LC-119_foto_do_celular.md).
- **Origem:** correção da etapa 13, em 28/12/2026.
- **Onde:** `app/modules/panes/router.py` e `upload_anexo`, em `app/modules/panes/service.py`.
- **O que acontece:** o limite por anexo (`MAX_UPLOAD_SIZE_MB`, padrão de 0,5 MB) é conferido antes de o servidor reduzir a imagem, e a tela não a reduz antes de enviar. Foto de celular costuma passar disso.
- **Impacto:** MÉDIA. A pane é registrada, mas a foto é recusada.
- **Sugestão:** reduzir a foto no aparelho antes do envio, ou aceitar imagens maiores na entrada e manter o limite para o arquivo guardado.

### LC-120 · Títulos quase invisíveis no celular 🔴
- **Origem:** correção da etapa 13, em 28/12/2026.
- **Onde:** `.mobile-section-title`, em `app/web/static/css/mobile.css`, sem cor própria.
- **O que acontece:** o título herda a cor escura do tema claro (`index.css`) sobre o fundo escuro do celular. Observado em "Nova Pane" e "Aeronaves na Linha de Voo".
- **Impacto:** BAIXA.
- **Sugestão:** usar `var(--mobile-text)` e conferir os demais títulos das telas `/m/`.
- **Situação:** código pronto, à espera da validação. As etiquetas ELT e ELE tinham o mesmo defeito. [Registro](resolvidos/modulo_mobile/LC-120_titulos_legiveis_no_celular.md).

### LC-121 · Trocar equipamento pelo S/N no celular 🟠
- **✅ Resolvido (28/12/2026, etapa 13):** Instala e troca pelo S/N da plaqueta, mesmo não cadastrado. [Registro](resolvidos/modulo_inventario/LC-121_trocar_sn_pelo_celular.md).
- **Origem:** pedido do responsável, em 28/12/2026.
- **Onde:** aba Inventário de `/m/aeronave/`, em `app/web/static/js/mobile/inventario_mobile.js`.
- **O que acontece:** a posição ocupada só tem "Remover", e a vazia só aceita S/N já cadastrado. O banco será preenchido aos poucos, a cada instalação.
- **Impacto:** MÉDIA.

### LC-122 · Manuais do sistema na pane do celular 🟠
- **✅ Resolvido (28/12/2026, etapa 13):** A pane lista o FIM e os manuais do seu sistema. [Registro](resolvidos/modulo_publicacoes/LC-122_manuais_na_pane_do_celular.md).
- **Origem:** pedido do responsável, em 28/12/2026.
- **Onde:** `/m/pane/`, em `app/web/templates/mobile/pane_detalhe.html`.
- **O que acontece:** a pane no celular não leva aos procedimentos do FIM nem aos manuais do sistema. No leitor, a trilha quebra em uma letra por linha.
- **Impacto:** MÉDIA.

### LC-123 · Solução longe da descrição na pane do celular 🔴
- **✅ Resolvido (28/12/2026, etapa 13):** Solução logo abaixo da descrição; o botão segue por último. [Registro](resolvidos/modulo_panes/LC-123_solucao_abaixo_da_descricao.md).
- **Origem:** pedido do responsável, em 28/12/2026.
- **Onde:** `/m/pane/`, em `app/web/templates/mobile/pane_detalhe.html`.
- **O que acontece:** a solução aplicada fica no fim da tela, depois de anexos, responsável e comentários.
- **Impacto:** BAIXA.

### LC-124 · Só a câmera para anexar foto no celular 🔴
- **✅ Resolvido (29/12/2026, etapa 13):** "Tirar foto" ou "Anexar imagem" da galeria. [Registro](resolvidos/modulo_panes/LC-124_anexar_da_galeria.md).
- **Origem:** pedido do responsável, em 29/12/2026, na validação do LC-119.
- **Onde:** `/m/pane/nova` e `/m/pane/`, em `app/web/templates/mobile/`.
- **O que acontece:** o botão abre direto a câmera, e não há como anexar uma imagem da galeria.
- **Impacto:** BAIXA.

### LC-125 · Avisos e botões com contraste abaixo do recomendado 🔴
- **Origem:** medição do LC-120, em 29/12/2026.
- **Onde:** avisos (`showToast`), em todo o sistema; no celular, também o texto de dica dos campos e os botões azuis.
- **O que acontece:** letra branca sobre o aviso amarelo (2,2) e o verde (2,5), quando o recomendado é 4,5. O aviso vermelho, as dicas dos campos e os botões azuis ficam entre 3,7 e 3,9. Dá para ler, mas cansa sob sol forte, na linha de voo.
- **Impacto:** BAIXA.
- **Sugestão:** letra escura nos avisos amarelo e verde, e um tom mais escuro no azul dos botões.

---

## 16. Ordem das correções

Definida em 22/12/2026: por módulo, uma etapa por vez, do core às publicações. O plano está em [`ROADMAP_CORRECOES.md`](correcoes/ROADMAP_CORRECOES.md) e a situação em [`NEXT_CORRECOES.md`](correcoes/NEXT_CORRECOES.md).

## 17. O que esta leitura não cobriu

- Nada foi testado em navegador real nem em celular.
- Não houve acesso a R2, contêiner ou VPS.
- O CSS e as 42 migrations foram inspecionados, não revisados linha a linha. A cadeia completa foi aplicada do zero em banco vazio, sem erro.

## 18. Soluções aplicadas

Preenchida a cada correção. O registro completo fica em `docs/backlog/resolvidos/<módulo>/LC-XX_*.md`.

| ID | Etapa | Data | Solução | Registro |
|---|:-:|---|---|---|
| LC-08 | 0 | 22/12/2026 | Banco e temporários fora do versionamento; teste impede que voltem | [registro](resolvidos/core_infra/LC-08_backup_de_banco_versionado.md) |
| LC-07 | 0 | 22/12/2026 | Script movido para `docs/legacy/scripts/`, com trava de execução | [registro](resolvidos/core_infra/LC-07_test_seed_refactor.md) |
| LC-99 | 0 | 22/12/2026 | Script movido para `docs/legacy/scripts/`, com trava de execução | [registro](resolvidos/core_infra/LC-99_cleanup_production.md) |
| LC-20 | 1 | 22/12/2026 | Chaves estrangeiras ligadas na suíte; nenhum erro novo na aplicação | [registro](resolvidos/core_infra/LC-20_chaves_estrangeiras_nos_testes.md) |
| LC-11 | 1 | 22/12/2026 | CSP enviada em todas as respostas, inclusive 403, 400 e 500 | [registro](resolvidos/core_infra/LC-11_csp_nas_respostas_de_erro.md) |
| LC-12 | 1 | 22/12/2026 | `/docs`, `/redoc` e `/openapi.json` desativados | [registro](resolvidos/core_infra/LC-12_tela_docs_desativada.md) |
| LC-15 | 1 | 22/12/2026 | Páginas de detalhe sem sessão levam ao login; a API segue com JSON 401 | [registro](resolvidos/core_infra/LC-15_pagina_sem_sessao.md) |
| LC-97 | 1 | 22/12/2026 | Service Worker limitado a `/m/`, com remoção do registro antigo | [registro](resolvidos/core_infra/LC-97_alcance_do_service_worker.md) |
| LC-96 | 1 | 22/12/2026 | Cache do celular passou a ser usado só sem conexão | [registro](resolvidos/core_infra/LC-96_cache_do_celular.md) |
| LC-13 | 1 | 22/12/2026 | Service Worker não intermedeia mais a fonte externa | [registro](resolvidos/core_infra/LC-13_fonte_com_service_worker.md) |
| LC-16 | 1 | 22/12/2026 | Modelo de configuração igual aos padrões reais, com teste | [registro](resolvidos/core_infra/LC-16_env_example.md) |
| LC-21 | 1 | 22/12/2026 | Versão em um só lugar, conferida com o CHANGELOG por teste | [registro](resolvidos/core_infra/LC-21_versao_da_api.md) |
| LC-22 | 1 | 22/12/2026 | `run_app.py` usa o mesmo banco padrão da aplicação | [registro](resolvidos/core_infra/LC-22_banco_padrao_do_run_app.md) |
| LC-23 | 1 | 22/12/2026 | `app/shared` não importa mais módulos; `print` trocado por log | [registro](resolvidos/core_infra/LC-23_shared_sem_dependencia_de_modulos.md) |
| LC-24 | 1 | 22/12/2026 | `python-jose` trocada por `PyJWT`; sessões abertas continuam valendo | [registro](resolvidos/core_infra/LC-24_biblioteca_de_tokens.md) |
| LC-25 | 1 | 22/12/2026 | Anexo gravado antes de agendar o tratamento da imagem | [registro](resolvidos/core_infra/LC-25_gravacao_antes_da_tarefa_de_fundo.md) |
| LC-27 | 2 | 22/12/2026 | Sair funciona com a sessão vencida e cancela a renovação | [registro](resolvidos/modulo_auth/LC-27_sair_com_sessao_vencida.md) |
| LC-28 | 2 | 22/12/2026 | Reenvio em até 30 s não encerra as sessões; depois disso, segue tratado como roubo | [registro](resolvidos/modulo_auth/LC-28_duas_abas_renovando.md) |
| LC-29 | 2 | 22/12/2026 | Login renova a sessão e volta à página pedida | [registro](resolvidos/modulo_auth/LC-29_renovar_ao_navegar.md) |
| LC-30 | 2 | 22/12/2026 | Contagem zera ao fim do bloqueio e a mensagem não revela a conta | [registro](resolvidos/modulo_auth/LC-30_bloqueio_por_tentativas.md) |
| LC-31 | 2 | 22/12/2026 | Trocar a senha encerra o acesso na hora; trigrama com 3 letras | [registro](resolvidos/modulo_auth/LC-31_troca_de_senha_e_trigrama.md) |
| LC-100 | 2 | 22/12/2026 | Script pede a conta e a senha, desfaz o bloqueio e encerra as sessões | [registro](resolvidos/modulo_auth/LC-100_reset_admin.md) |
| LC-03 | 3 | 22/12/2026 | Data de início de operação opcional; o cadastro pela tela funciona | [registro](resolvidos/modulo_aeronaves/LC-03_cadastro_de_aeronave.md) |
| LC-33 | 3 | 22/12/2026 | Formulário mostra todas as situações e só envia a que mudou | [registro](resolvidos/modulo_aeronaves/LC-33_editar_aeronave_parada.md) |
| LC-35 | 3 | 22/12/2026 | Escolha manual respeitada, inspeção trava a situação e a reativação recalcula | [registro](resolvidos/modulo_aeronaves/LC-35_situacao_da_aeronave.md) |
| LC-41 | 3 | 22/12/2026 | A API diz qual campo está vazio, e a tela mostra o motivo | [registro](resolvidos/modulo_aeronaves/LC-41_mensagem_campo_vazio.md) |
| LC-04 | 4 | 22/12/2026 | Posição fora da planilha não muda, P/N com final diferente é aceito e a tela lista o que não foi importado | [registro](resolvidos/modulo_inventario/LC-04_carga_inicial_pela_planilha.md) |
| LC-43 | 4 | 22/12/2026 | Quem instalou e quem removeu ficam registrados separadamente | [registro](resolvidos/modulo_inventario/LC-43_quem_instalou_e_quem_removeu.md) |
| LC-44 | 4 | 22/12/2026 | Remoção anterior à instalação ou repetida é recusada, com o motivo | [registro](resolvidos/modulo_inventario/LC-44_data_da_remocao.md) |
| LC-45 | 4 | 22/12/2026 | Inventário respeita a ordem definida em Configurações | [registro](resolvidos/modulo_inventario/LC-45_ordem_de_exibicao.md) |
| LC-46 | 4 | 22/12/2026 | Confere P/N e posição ativa; cada erro tem sua mensagem | [registro](resolvidos/modulo_inventario/LC-46_mensagens_de_instalacao.md) |
| LC-47 | 4 | 22/12/2026 | Só posições ativas entram na conta de slots vazios | [registro](resolvidos/modulo_inventario/LC-47_slots_vazios.md) |
| LC-48 | 4 | 22/12/2026 | P/N aparece na lista de slots desde a primeira abertura | [registro](resolvidos/modulo_inventario/LC-48_pn_na_lista_de_slots.md) |
| LC-49 | 4 | 22/12/2026 | Proteção mantida; a mensagem explica o motivo e o caminho | [registro](resolvidos/modulo_inventario/LC-49_exclusao_de_item.md) |
| LC-50 | 4 | 22/12/2026 | Texto vazio recusado, campos opcionais podem ser limpos e histórico com teto | [registro](resolvidos/modulo_inventario/LC-50_campos_vazios_no_cadastro.md) |
| LC-51 | 4 | 22/12/2026 | Filtro faz um pedido só, sem resultado atrasado; erro de remoção mostra o motivo | [registro](resolvidos/modulo_inventario/LC-51_filtro_e_erro_de_remocao.md) |
| LC-52 | 4 | 22/12/2026 | Comentários corrigidos | [registro](resolvidos/modulo_inventario/LC-52_comentarios_desatualizados.md) |
| LC-102 | 4 | 22/12/2026 | Três scripts aposentados, com trava contra execução | [registro](resolvidos/modulo_inventario/LC-102_scripts_de_slots.md) |
| LC-02 | 5 | 22/12/2026 | Situação calculada pela data em todas as telas e PDFs; prorrogação avisa faltando 7 dias | [registro](resolvidos/modulo_vencimentos/LC-02_mesma_situacao_em_todas_as_telas.md) |
| LC-53 | 5 | 22/12/2026 | Posição inativa sai da matriz, dos PDFs e das contas | [registro](resolvidos/modulo_vencimentos/LC-53_posicao_inativa_na_matriz.md) |
| LC-54 | 5 | 22/12/2026 | O cabeçalho da matriz soma os controles de P/Ns com o mesmo nome | [registro](resolvidos/modulo_vencimentos/LC-54_nomes_genericos_repetidos.md) |
| LC-55 | 5 | 22/12/2026 | Dias de 1 a 365, somados ao prazo já estendido; cancelar volta à anterior | [registro](resolvidos/modulo_vencimentos/LC-55_prorrogacao.md) |
| LC-57 | 5 | 22/12/2026 | A carga inicial usa o P/N que existe | [registro](resolvidos/modulo_vencimentos/LC-57_pn_do_mdp_na_carga.md) |
| LC-58 | 5 | 22/12/2026 | Consulta por item considera a prorrogação; código sem espaços; bloqueio de exclusão mantido | [registro](resolvidos/modulo_vencimentos/LC-58_consulta_por_item_e_codigo.md) |
| LC-59 | 5 | 22/12/2026 | A rota da matriz declara o formato da resposta | [registro](resolvidos/modulo_vencimentos/LC-59_formato_da_matriz.md) |
| LC-107 | 5 | 22/12/2026 | Um só nome, `DESINSTALADO`, na API e nas telas | [registro](resolvidos/modulo_vencimentos/LC-107_posicao_sem_equipamento.md) |
| LC-111 | 5 | 22/12/2026 | Data anterior aceita com confirmação e motivo, para quem registra execução | [registro](resolvidos/modulo_vencimentos/LC-111_data_retroativa.md) |
| LC-112 | 5 | 22/12/2026 | Vencimentos aparecem no Calendário e no Dashboard, agrupados por aeronave e dia | [registro](resolvidos/modulo_vencimentos/LC-112_vencimentos_no_calendario.md) |
| LC-10 | 6 | 22/12/2026 | PDF aberto na janela com o PDF.js, e botão Baixar | [registro](resolvidos/modulo_panes/LC-10_anexo_em_pdf.md) |
| LC-32 | 6 | 22/12/2026 | Resposta 404 com mensagem clara, na criação e na edição | [registro](resolvidos/modulo_panes/LC-32_sistema_ata_inexistente.md) |
| LC-34 | 6 | 22/12/2026 | Todos atribuem a qualquer militar ativo, ao criar e depois | [registro](resolvidos/modulo_panes/LC-34_atribuir_responsavel.md) |
| LC-36 | 6 | 22/12/2026 | Exportação, detalhes, filtros e código no horário da unidade | [registro](resolvidos/modulo_panes/LC-36_horarios_da_exportacao.md) |
| LC-38 | 6 | 22/12/2026 | O endereço abre o formulário; o botão do Dashboard segue oculto | [registro](resolvidos/modulo_panes/LC-38_atalho_registrar_pane.md) |
| LC-39 | 6 | 22/12/2026 | A edição retira o sistema ATA | [registro](resolvidos/modulo_panes/LC-39_retirar_sistema_ata.md) |
| LC-40 | 6 | 22/12/2026 | Campo retirado do pedido; vale a função do cadastro | [registro](resolvidos/modulo_panes/LC-40_papel_do_responsavel.md) |
| LC-42 | 6 | 22/12/2026 | Código e comentários só com SQLite | [registro](resolvidos/modulo_panes/LC-42_comentarios_postgresql.md) |
| LC-110 | 2 e 6 | 22/12/2026 | Indisponibilidades só no Calendário, visíveis no Efetivo, no Dashboard e ao atribuir panes | [registro](resolvidos/modulo_auth/LC-110_indisponibilidades_no_calendario.md) |
| LC-60 | 7 | 22/12/2026 | Texto tratado nos dois PDFs; textos longos continuam na página seguinte | [registro](resolvidos/modulo_inspecoes/LC-60_texto_digitado_no_pdf.md) |
| LC-61 | 7 | 22/12/2026 | Exportação traz todas as inspeções do filtro | [registro](resolvidos/modulo_inspecoes/LC-61_exportacao_cortada.md) |
| LC-62 | 7 | 22/12/2026 | Tarefa desativada não entra; tipo sem tarefas só avisa | [registro](resolvidos/modulo_inspecoes/LC-62_tarefa_desativada_e_tipo_sem_tarefas.md) |
| LC-63 | 7 | 22/12/2026 | A aeronave estocada volta a estocada ao fim da inspeção | [registro](resolvidos/modulo_inspecoes/LC-63_aeronave_estocada.md) |
| LC-64 | 7 | 22/12/2026 | Autor e data do cancelamento, campo "Executado por" e registro de quem lançou | [registro](resolvidos/modulo_inspecoes/LC-64_autoria_do_cancelamento_e_do_lancamento.md) |
| LC-65 | 7 | 22/12/2026 | Nome na falta do trigrama, horário local, ordem do Inventário e colunas com o nome certo | [registro](resolvidos/modulo_inspecoes/LC-65_pdf_trigrama_horario_e_ordem.md) |
| LC-66 | 7 | 22/12/2026 | Aviso visível abaixo do campo DPE | [registro](resolvidos/modulo_inspecoes/LC-66_aviso_sem_duracao.md) |
| LC-67 | 7 | 22/12/2026 | A confirmação segue a RN-15, e o aviso informa a situação da aeronave | [registro](resolvidos/modulo_inspecoes/LC-67_texto_da_confirmacao.md) |
| LC-68 | 7 | 22/12/2026 | Arquivo removido | [registro](resolvidos/modulo_inspecoes/LC-68_template_sem_rota.md) |
| LC-37 | 6 e 7 | 22/12/2026 | Listas de panes e de inspeções paginadas, com o total | [registro](resolvidos/modulo_panes/LC-37_lista_paginada.md) |
| LC-108 | 3, 4 e 7 | 22/12/2026 | As quatro divergências de permissão decididas pelo responsável | [registro](resolvidos/core_infra/LC-108_permissoes_por_perfil.md) |
| LC-14 | 1 a 7 | 22/12/2026 | `escapeHtml` protege atributos e é usado em todas as telas apontadas | [registro](resolvidos/core_infra/LC-14_texto_sem_protecao_na_tela.md) |
| LC-72 | 8 | 23/12/2026 | O cartão mostra o serial que saiu, mesmo em trocas no mesmo dia | [registro](resolvidos/modulo_encarregado/LC-72_serial_que_saiu.md) |
| LC-73 | 8 | 23/12/2026 | Item fica até a ciência; total real, aviso de corte e botão "Dar ciência em todos" | [registro](resolvidos/modulo_encarregado/LC-73_itens_escondidos.md) |
| LC-74 | 8 | 23/12/2026 | A ciência só é aceita para alteração que existe e está na lista | [registro](resolvidos/modulo_encarregado/LC-74_ciencia_sem_registro.md) |
| LC-75 | 8 | 23/12/2026 | Textos validados, aviso de aeronave inativa, observação apagável e autoria da exclusão | [registro](resolvidos/modulo_pedidos/LC-75_validacao_e_autoria.md) |
| LC-76 | 8 | 23/12/2026 | A paginação usa o total da própria lista e ignora respostas atrasadas | [registro](resolvidos/modulo_pedidos/LC-76_paginacao.md) |
| LC-69 | 9 | 23/12/2026 | Data sem fuso vale como hora da unidade; campo obrigatório vazio é recusado com mensagem | [registro](resolvidos/modulo_calendario/LC-69_data_vazia_ou_sem_fuso.md) |
| LC-70 | 9 | 23/12/2026 | Dias vizinhos preenchidos, visão anual correta e falhas avisadas sem perder o que foi digitado | [registro](resolvidos/modulo_calendario/LC-70_grade_e_erros.md) |
| LC-71 | 9 | 23/12/2026 | Acentuação corrigida na tela, nas mensagens e nos tipos gravados; teste impede caracteres corrompidos | [registro](resolvidos/modulo_calendario/LC-71_acentuacao.md) |
| LC-114 | 9 | 23/12/2026 | A tela renova o token e repete a gravação uma vez; a proteção não muda | [registro](resolvidos/core_infra/LC-114_gravar_com_duas_abas.md) |
| LC-93 | 1 a 9 | 23/12/2026 | Base única de fuso, adotada em todos os módulos | [registro](resolvidos/core_infra/LC-93_fuso_horario.md) |
| LC-01 | 10 | 23/12/2026 | A atualização move os PDFs para o acervo e guarda o manual anterior | [registro](resolvidos/modulo_publicacoes/LC-01_publicacao_apagava_os_pdfs.md) |
| LC-06 | 10 | 23/12/2026 | Só a operação sem processo vivo é recuperada na partida | [registro](resolvidos/modulo_publicacoes/LC-06_envio_derrubado_ao_iniciar.md) |
| LC-26 | 10 | 23/12/2026 | Envio antigo removido; o novo confere código, lista e tamanho | [registro](resolvidos/modulo_publicacoes/LC-26_partes_locais_sem_validacao.md) |
| LC-77 | 10 | 23/12/2026 | Toda falha encerra a operação e mostra o motivo | [registro](resolvidos/modulo_publicacoes/LC-77_falha_deixava_o_envio_preso.md) |
| LC-78 | 10 | 23/12/2026 | MD5 conferido por arquivo; revisão guardada pode ser apagada | [registro](resolvidos/modulo_publicacoes/LC-78_copia_e_hash_nao_gravados.md) |
| LC-79 | 10 | 23/12/2026 | Botão "Voltar a esta revisão" repõe o manual guardado | [registro](resolvidos/modulo_publicacoes/LC-79_edicao_arquivada_nao_voltava.md) |
| LC-80 | 10 | 23/12/2026 | Cada parte recebida renova o prazo do envio | [registro](resolvidos/modulo_publicacoes/LC-80_limpeza_derrubava_envio_ativo.md) |
| LC-81 | 10 | 23/12/2026 | Sem registro de consulta; tabela removida | [registro](resolvidos/modulo_publicacoes/LC-81_acesso_contado_por_parte.md) |
| LC-82 | 10 | 23/12/2026 | Retirar só move o manual; apagar vale para o guardado | [registro](resolvidos/modulo_publicacoes/LC-82_exclusao_antes_de_confirmar.md) |
| LC-83 | 10 | 23/12/2026 | Cancelar só vale durante o envio e limpa os temporários | [registro](resolvidos/modulo_publicacoes/LC-83_cancelar_encerrava_processo_errado.md) |
| LC-84 | 10 | 23/12/2026 | A situação vem do servidor, igual em todas as abas | [registro](resolvidos/modulo_publicacoes/LC-84_envio_em_outra_aba.md) |
| LC-85 | 10 | 23/12/2026 | Dados conferidos, aplicabilidade visível e editável, um só anexo principal | [registro](resolvidos/modulo_publicacoes/LC-85_publicacoes_avulsas.md) |
| LC-86 | 10 | 23/12/2026 | Aviso com o que fazer, e "Verificar acervo" refaz o índice | [registro](resolvidos/modulo_publicacoes/LC-86_indice_corrompido.md) |
| LC-87 | 10 | 23/12/2026 | Só aceita partes de um envio aberto e aprovado | [registro](resolvidos/modulo_publicacoes/LC-87_parte_sem_conferir_o_envio.md) |
| LC-88 | 10 | 23/12/2026 | A trilha é montada a partir do próprio documento | [registro](resolvidos/modulo_publicacoes/LC-88_trilha_e_arvore_erradas.md) |
| LC-89 | 10 | 23/12/2026 | A pane mostra todos os procedimentos do ATA, com o total | [registro](resolvidos/modulo_publicacoes/LC-89_fim_cortado_em_20.md) |
| LC-90 | 10 | 23/12/2026 | Visualizador oficial do PDF.js no lugar do antigo | [registro](resolvidos/modulo_publicacoes/LC-90_clique_perdido.md) |
| LC-91 | 10 | 23/12/2026 | Uma fonte só; pasta sem PDF não vira manual; qualquer FIM serve | [registro](resolvidos/modulo_publicacoes/LC-91_indice_e_banco_fora_de_sincronia.md) |
| LC-113 | 10 | 23/12/2026 | Cada documento abre na própria página | [registro](resolvidos/modulo_publicacoes/LC-113_trocar_de_documento.md) |
| LC-98 | 11 | 23/12/2026 | Sem mensagens de depuração, aviso em português e janela sem ação repetida | [registro](resolvidos/core_infra/LC-98_restos_de_desenvolvimento.md) |
| LC-101 | 11 | 23/12/2026 | Apaga só panes e inspeções, com cópia do banco e confirmação | [registro](resolvidos/core_infra/LC-101_limpeza_dos_dados_de_teste.md) |
| LC-103 | 11 | 23/12/2026 | A carga só cria o que falta; recriar o banco pede confirmação | [registro](resolvidos/core_infra/LC-103_repetir_a_carga_inicial.md) |
| LC-104 | 11 | 23/12/2026 | Os PDFs saem em `docs/legacy/` | [registro](resolvidos/core_infra/LC-104_geradores_de_checklist.md) |
| LC-105 | 11 | 23/12/2026 | Sobras removidas do repositório | [registro](resolvidos/core_infra/LC-105_sobras_na_raiz.md) |
| LC-115 | 11 | 23/12/2026 | Banco novo volta a ser criado; teste automático impede que se repita | [registro](resolvidos/core_infra/LC-115_banco_novo_pelas_migrations.md) |
| LC-116 | 11 | 23/12/2026 | Acentuação corrigida; um teste confere as mensagens de todos os módulos | [registro](resolvidos/modulo_inspecoes/LC-116_mensagens_sem_acento.md) |
| LC-117 | 11 | 23/12/2026 | Uma regra única recusa o campo em branco | [registro](resolvidos/core_infra/LC-117_campo_so_com_espacos.md) |
| LC-118 | 11 | 24/12/2026 | Conexão cortada não encerra mais a sessão | [registro](resolvidos/core_infra/LC-118_login_fora_de_hora.md) |
| LC-09 | 13 | 28/12/2026 | Prévia aparece sem afrouxar a CSP | [registro](resolvidos/modulo_panes/LC-09_previa_da_foto_no_celular.md) |
| LC-56 | 13 | 28/12/2026 | Item prorrogado mostra a data nova e a original | [registro](resolvidos/modulo_vencimentos/LC-56_data_prorrogada_no_celular.md) |
| LC-92 | 13 | 28/12/2026 | No celular, volta para a Linha de Voo no lugar do cabeçalho | [registro](resolvidos/modulo_publicacoes/LC-92_manuais_no_celular.md) |
| LC-95 | 13 | 28/12/2026 | Estocada tem contador e filtro próprios | [registro](resolvidos/modulo_aeronaves/LC-95_estocada_no_celular.md) |
| LC-109 | 13 | 28/12/2026 | Oferece todo item sem instalação ativa | [registro](resolvidos/modulo_inventario/LC-109_instalar_pelo_celular.md) |
| LC-121 | 13 | 28/12/2026 | Instala e troca pelo S/N da plaqueta, mesmo não cadastrado | [registro](resolvidos/modulo_inventario/LC-121_trocar_sn_pelo_celular.md) |
| LC-122 | 13 | 28/12/2026 | A pane lista o FIM e os manuais do seu sistema | [registro](resolvidos/modulo_publicacoes/LC-122_manuais_na_pane_do_celular.md) |
| LC-123 | 13 | 28/12/2026 | Solução logo abaixo da descrição; o botão segue por último | [registro](resolvidos/modulo_panes/LC-123_solucao_abaixo_da_descricao.md) |
| LC-119 | 13 | 29/12/2026 | Aceita até 5 MB, comprime de verdade e avisa quando passa | [registro](resolvidos/modulo_panes/LC-119_foto_do_celular.md) |
| LC-124 | 13 | 29/12/2026 | "Tirar foto" ou "Anexar imagem" da galeria | [registro](resolvidos/modulo_panes/LC-124_anexar_da_galeria.md) |
