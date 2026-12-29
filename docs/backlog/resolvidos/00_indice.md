# Índice de Documentos Resolvidos (`docs/backlog/resolvidos/`)

Este diretório contém a documentação histórica, relatórios de auditoria e especificações de bugs/features resolvidos no projeto **SAA29**, agrupados por módulo.

---

## 📂 Estrutura de Pastas por Módulo

### 1. `modulo_auth/` (Autenticação, Sessão e RBAC)
- [LC-27_sair_com_sessao_vencida.md](modulo_auth/LC-27_sair_com_sessao_vencida.md) — Sair funciona com a sessão vencida e cancela a renovação.
- [LC-28_duas_abas_renovando.md](modulo_auth/LC-28_duas_abas_renovando.md) — Reenvio em até 30 s não encerra as sessões; depois disso, segue tratado como roubo.
- [LC-29_renovar_ao_navegar.md](modulo_auth/LC-29_renovar_ao_navegar.md) — Login renova a sessão e volta à página pedida.
- [LC-30_bloqueio_por_tentativas.md](modulo_auth/LC-30_bloqueio_por_tentativas.md) — Contagem zera ao fim do bloqueio e a mensagem não revela a conta.
- [LC-31_troca_de_senha_e_trigrama.md](modulo_auth/LC-31_troca_de_senha_e_trigrama.md) — Trocar a senha encerra o acesso na hora; trigrama com 3 letras.
- [LC-100_reset_admin.md](modulo_auth/LC-100_reset_admin.md) — Script pede a conta e a senha, desfaz o bloqueio e encerra as sessões.
- [LC-110_indisponibilidades_no_calendario.md](modulo_auth/LC-110_indisponibilidades_no_calendario.md) — Indisponibilidades só no Calendário, visíveis no Efetivo, no Dashboard e ao atribuir panes.
- [badge_encarregado.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_auth/badge_encarregado.md)
- [bug_login_csrf_producao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_auth/bug_login_csrf_producao.md)
- [feature_encarregado_alteracoes_pendentes.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_auth/feature_encarregado_alteracoes_pendentes.md)
- [feature_encarregado_alteracoes_pendentes_plano.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_auth/feature_encarregado_alteracoes_pendentes_plano.md)
- [implementacao_rbac_v2.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_auth/implementacao_rbac_v2.md)
- [pane_login_csrf_e_lockout.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_auth/pane_login_csrf_e_lockout.md)

### 2. `modulo_calendario/` (Agendamentos e Bloqueios de Calendário)
- [LC-69_data_vazia_ou_sem_fuso.md](modulo_calendario/LC-69_data_vazia_ou_sem_fuso.md) — Data sem fuso vale como hora da unidade; campo obrigatório vazio é recusado com mensagem.
- [LC-70_grade_e_erros.md](modulo_calendario/LC-70_grade_e_erros.md) — Dias vizinhos preenchidos, visão anual correta e falhas avisadas sem perder o que foi digitado.
- [LC-71_acentuacao.md](modulo_calendario/LC-71_acentuacao.md) — Acentuação corrigida na tela, nas mensagens e nos tipos gravados; teste impede caracteres corrompidos.
- [bug_calendario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_calendario/bug_calendario.md)
- [bug_calendario_plano.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_calendario/bug_calendario_plano.md)
- [duvidas.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_calendario/duvidas.md)
- [ideia_modo_calendario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_calendario/ideia_modo_calendario.md)
- [modulo_calendario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_calendario/modulo_calendario.md)
- [modulo_calendario_ideia.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_calendario/modulo_calendario_ideia.md)
- [plano_impl_calendario_dashboard.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_calendario/plano_impl_calendario_dashboard.md)
- [plano_implementacao_calendario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_calendario/plano_implementacao_calendario.md)
- [revisor_calendario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_calendario/revisor_calendario.md)

### 3. `modulo_dashboard/` (Painel Geral e Estatísticas)
- [implementacao_dashboard.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_dashboard/implementacao_dashboard.md)
- [plano_implementacao_dashboard.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_dashboard/plano_implementacao_dashboard.md)

### 3.1. `modulo_aeronaves/` (Cadastro e Situação da Frota)
- [LC-03_cadastro_de_aeronave.md](modulo_aeronaves/LC-03_cadastro_de_aeronave.md) — Data de início de operação opcional; o cadastro pela tela funciona.
- [LC-33_editar_aeronave_parada.md](modulo_aeronaves/LC-33_editar_aeronave_parada.md) — Formulário mostra todas as situações e só envia a que mudou.
- [LC-35_situacao_da_aeronave.md](modulo_aeronaves/LC-35_situacao_da_aeronave.md) — Escolha manual respeitada, inspeção trava a situação e a reativação recalcula.
- [LC-41_mensagem_campo_vazio.md](modulo_aeronaves/LC-41_mensagem_campo_vazio.md) — A API diz qual campo está vazio, e a tela mostra o motivo.

### 4. `modulo_inventario/` (Aeronaves, Equipamentos, Slots e Importação XLSX)
- [bug_carregamento_xlsx.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inventario/bug_carregamento_xlsx.md)
- [bug_inventario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inventario/bug_inventario.md)
- [bug_inventario_plano_correcao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inventario/bug_inventario_plano_correcao.md)
- [cores_aeronaves.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inventario/cores_aeronaves.md)
- [implementacao_refactor_slot_posicao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inventario/implementacao_refactor_slot_posicao.md)
- [enhange_gerenciar_inventario.md](modulo_inventario/enhange_gerenciar_inventario.md) — SPEC-CONF-001: gestão de equipamentos, slots e inventário. Em produção em 2026-08-31.
- [plano_implementacao.md](modulo_inventario/plano_implementacao.md) — plano de execução da SPEC-CONF-001, com o registro do que a implementação revelou (§0.3).
- [conferencia_siloms.md](modulo_inventario/conferencia_siloms.md) — conferência do inventário com a planilha do SILOMS, somente leitura. Na `development` em 2026-12-22.
- [LC-04_carga_inicial_pela_planilha.md](modulo_inventario/LC-04_carga_inicial_pela_planilha.md) — Posição fora da planilha não muda, P/N com final diferente é aceito e a tela lista o que não foi importado.
- [LC-43_quem_instalou_e_quem_removeu.md](modulo_inventario/LC-43_quem_instalou_e_quem_removeu.md) — Quem instalou e quem removeu ficam registrados separadamente.
- [LC-44_data_da_remocao.md](modulo_inventario/LC-44_data_da_remocao.md) — Remoção anterior à instalação ou repetida é recusada, com o motivo.
- [LC-45_ordem_de_exibicao.md](modulo_inventario/LC-45_ordem_de_exibicao.md) — Inventário respeita a ordem definida em Configurações.
- [LC-46_mensagens_de_instalacao.md](modulo_inventario/LC-46_mensagens_de_instalacao.md) — Confere P/N e posição ativa; cada erro tem sua mensagem.
- [LC-47_slots_vazios.md](modulo_inventario/LC-47_slots_vazios.md) — Só posições ativas entram na conta de slots vazios.
- [LC-48_pn_na_lista_de_slots.md](modulo_inventario/LC-48_pn_na_lista_de_slots.md) — P/N aparece na lista de slots desde a primeira abertura.
- [LC-49_exclusao_de_item.md](modulo_inventario/LC-49_exclusao_de_item.md) — Proteção mantida; a mensagem explica o motivo e o caminho.
- [LC-50_campos_vazios_no_cadastro.md](modulo_inventario/LC-50_campos_vazios_no_cadastro.md) — Texto vazio recusado, campos opcionais podem ser limpos e histórico com teto.
- [LC-51_filtro_e_erro_de_remocao.md](modulo_inventario/LC-51_filtro_e_erro_de_remocao.md) — Filtro faz um pedido só, sem resultado atrasado; erro de remoção mostra o motivo.
- [LC-52_comentarios_desatualizados.md](modulo_inventario/LC-52_comentarios_desatualizados.md) — Comentários corrigidos.
- [LC-102_scripts_de_slots.md](modulo_inventario/LC-102_scripts_de_slots.md) — Três scripts aposentados, com trava contra execução.

> Os três links acima são **relativos**; os demais desta página são caminhos absolutos de uma máquina Windows (`file:///c:/Users/brgar/...`) e não abrem em outros computadores. Vale migrar os antigos quando alguém encostar neste arquivo.

### 4.2. `modulo_vencimentos/` (Prazos, Prorrogações e Execuções)
- [LC-02_mesma_situacao_em_todas_as_telas.md](modulo_vencimentos/LC-02_mesma_situacao_em_todas_as_telas.md) — Situação calculada pela data em todas as telas e PDFs; prorrogação avisa faltando 7 dias.
- [LC-53_posicao_inativa_na_matriz.md](modulo_vencimentos/LC-53_posicao_inativa_na_matriz.md) — Posição inativa sai da matriz, dos PDFs e das contas.
- [LC-54_nomes_genericos_repetidos.md](modulo_vencimentos/LC-54_nomes_genericos_repetidos.md) — O cabeçalho da matriz soma os controles de P/Ns com o mesmo nome.
- [LC-55_prorrogacao.md](modulo_vencimentos/LC-55_prorrogacao.md) — Dias de 1 a 365, somados ao prazo já estendido; cancelar volta à anterior.
- [LC-57_pn_do_mdp_na_carga.md](modulo_vencimentos/LC-57_pn_do_mdp_na_carga.md) — A carga inicial usa o P/N que existe.
- [LC-58_consulta_por_item_e_codigo.md](modulo_vencimentos/LC-58_consulta_por_item_e_codigo.md) — Consulta por item considera a prorrogação; código sem espaços; bloqueio de exclusão mantido.
- [LC-59_formato_da_matriz.md](modulo_vencimentos/LC-59_formato_da_matriz.md) — A rota da matriz declara o formato da resposta.
- [LC-107_posicao_sem_equipamento.md](modulo_vencimentos/LC-107_posicao_sem_equipamento.md) — Um só nome, `DESINSTALADO`, na API e nas telas.
- [LC-111_data_retroativa.md](modulo_vencimentos/LC-111_data_retroativa.md) — Data anterior aceita com confirmação e motivo, para quem registra execução.
- [LC-112_vencimentos_no_calendario.md](modulo_vencimentos/LC-112_vencimentos_no_calendario.md) — Vencimentos aparecem no Calendário e no Dashboard, agrupados por aeronave e dia.

### 4.3. `modulo_encarregado/` (Ciência de Alterações)
- [feature_encarregado_ciencia.md](modulo_encarregado/feature_encarregado_ciencia.md) — especificação v2.0 da tela de ciência.
- [motivo_e_observacao.md](modulo_encarregado/motivo_e_observacao.md) — Motivo e observação opcionais na ciência, e um cartão por troca.
- [LC-72_serial_que_saiu.md](modulo_encarregado/LC-72_serial_que_saiu.md) — O cartão mostra o serial que saiu, mesmo em trocas no mesmo dia.
- [LC-73_itens_escondidos.md](modulo_encarregado/LC-73_itens_escondidos.md) — Item fica até a ciência; total real, aviso de corte e botão "Dar ciência em todos".
- [LC-74_ciencia_sem_registro.md](modulo_encarregado/LC-74_ciencia_sem_registro.md) — A ciência só é aceita para alteração que existe e está na lista.

### 4.1. `modulo_pedidos/` (Central de Pedidos — Reposição/Substituição de Equipamentos)
- [feature_controle_pedidos.md](modulo_pedidos/feature_controle_pedidos.md) — especificação v2.0, módulo desacoplado de INVENTÁRIO/VENCIMENTOS. Em produção desde 2026-08-31.
- [plano_implementacao.md](modulo_pedidos/plano_implementacao.md) — plano de execução, com 28 testes automatizados (`tests/unit/test_pedidos.py`).
- [mockup_pedidos.html](modulo_pedidos/mockup_pedidos.html) — mockup aprovado da tela `/pedidos`.
- [LC-75_validacao_e_autoria.md](modulo_pedidos/LC-75_validacao_e_autoria.md) — Textos validados, aviso de aeronave inativa, observação apagável e autoria da exclusão.
- [LC-76_paginacao.md](modulo_pedidos/LC-76_paginacao.md) — A paginação usa o total da própria lista e ignora respostas atrasadas.

> Os três links acima são **relativos** (mesmo padrão adotado para as entradas mais recentes de `modulo_inventario/`).

### 5. `modulo_inspecoes/` (Inspeções, Ordens de Serviço e Tarefas)
- [adicionar_anexo_inspecao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inspecoes/adicionar_anexo_inspecao.md)
- [bug_usuario_vencimentos.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inspecoes/bug_usuario_vencimentos.md)
- [concluir_inspecao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inspecoes/concluir_inspecao.md)
- [feature_campos_catalogo_tarefas.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inspecoes/feature_campos_catalogo_tarefas.md)
- [fix_status_inspecao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inspecoes/fix_status_inspecao.md)
- [imprimir_os_inspecao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inspecoes/imprimir_os_inspecao.md)
- [remover_tarefa_inspecao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inspecoes/remover_tarefa_inspecao.md)
- [tarefas_mudanca_status.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_inspecoes/tarefas_mudanca_status.md)
- [LC-60_texto_digitado_no_pdf.md](modulo_inspecoes/LC-60_texto_digitado_no_pdf.md) — Texto tratado nos dois PDFs; textos longos continuam na página seguinte.
- [LC-61_exportacao_cortada.md](modulo_inspecoes/LC-61_exportacao_cortada.md) — Exportação traz todas as inspeções do filtro.
- [LC-62_tarefa_desativada_e_tipo_sem_tarefas.md](modulo_inspecoes/LC-62_tarefa_desativada_e_tipo_sem_tarefas.md) — Tarefa desativada não entra; tipo sem tarefas só avisa.
- [LC-63_aeronave_estocada.md](modulo_inspecoes/LC-63_aeronave_estocada.md) — A aeronave estocada volta a estocada ao fim da inspeção.
- [LC-64_autoria_do_cancelamento_e_do_lancamento.md](modulo_inspecoes/LC-64_autoria_do_cancelamento_e_do_lancamento.md) — Autor e data do cancelamento, campo "Executado por" e registro de quem lançou.
- [LC-65_pdf_trigrama_horario_e_ordem.md](modulo_inspecoes/LC-65_pdf_trigrama_horario_e_ordem.md) — Nome na falta do trigrama, horário local, ordem do Inventário e colunas com o nome certo.
- [LC-66_aviso_sem_duracao.md](modulo_inspecoes/LC-66_aviso_sem_duracao.md) — Aviso visível abaixo do campo DPE.
- [LC-67_texto_da_confirmacao.md](modulo_inspecoes/LC-67_texto_da_confirmacao.md) — A confirmação segue a RN-15, e o aviso informa a situação da aeronave.
- [LC-68_template_sem_rota.md](modulo_inspecoes/LC-68_template_sem_rota.md) — Arquivo removido.
- [LC-116_mensagens_sem_acento.md](modulo_inspecoes/LC-116_mensagens_sem_acento.md) — Mensagens acentuadas; um teste confere todos os módulos.

### 6. `modulo_panes/` (Registro de Panes, Imagens e Código ATA 2200)
- [bug_editar_pane.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_panes/bug_editar_pane.md)
- [implementacao_editor_imagem.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_panes/implementacao_editor_imagem.md)
- [lista_sistema_ata2200.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_panes/lista_sistema_ata2200.md)
- [otimizacao_imagens_panes.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_panes/otimizacao_imagens_panes.md)
- [ux_pane_sistemas.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/modulo_panes/ux_pane_sistemas.md)
- [LC-10_anexo_em_pdf.md](modulo_panes/LC-10_anexo_em_pdf.md) — PDF aberto na janela com o PDF.js, e botão Baixar.
- [LC-32_sistema_ata_inexistente.md](modulo_panes/LC-32_sistema_ata_inexistente.md) — Resposta 404 com mensagem clara, na criação e na edição.
- [LC-34_atribuir_responsavel.md](modulo_panes/LC-34_atribuir_responsavel.md) — Todos atribuem a qualquer militar ativo, ao criar e depois.
- [LC-36_horarios_da_exportacao.md](modulo_panes/LC-36_horarios_da_exportacao.md) — Exportação, detalhes, filtros e código no horário da unidade.
- [LC-37_lista_paginada.md](modulo_panes/LC-37_lista_paginada.md) — listas de panes e de inspeções paginadas, com o total.
- [LC-38_atalho_registrar_pane.md](modulo_panes/LC-38_atalho_registrar_pane.md) — O endereço abre o formulário; o botão do Dashboard segue oculto.
- [LC-39_retirar_sistema_ata.md](modulo_panes/LC-39_retirar_sistema_ata.md) — A edição retira o sistema ATA.
- [LC-40_papel_do_responsavel.md](modulo_panes/LC-40_papel_do_responsavel.md) — Campo retirado do pedido; vale a função do cadastro.
- [LC-42_comentarios_postgresql.md](modulo_panes/LC-42_comentarios_postgresql.md) — Código e comentários só com SQLite.

### 7. `core_infra/` (Infraestrutura, Storage R2, Refatorações Globais e PWA Mobile)
- [fix_srp_main.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/core_infra/fix_srp_main.md)
- [implementacao_jsdoc.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/core_infra/implementacao_jsdoc.md)
- [implementacao_mobile.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/core_infra/implementacao_mobile.md)
- [implementacao_mobile_plano.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/core_infra/implementacao_mobile_plano.md)
- [plano_correcao_r2_manager.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/core_infra/plano_correcao_r2_manager.md)
- [LC-07_test_seed_refactor.md](core_infra/LC-07_test_seed_refactor.md) — script que apagava slots e P/Ns, aposentado.
- [LC-08_backup_de_banco_versionado.md](core_infra/LC-08_backup_de_banco_versionado.md) — banco e temporários fora do versionamento.
- [LC-99_cleanup_production.md](core_infra/LC-99_cleanup_production.md) — script que apagava panes e itens, aposentado.
- [LC-106_credenciais_em_documentos.md](core_infra/LC-106_credenciais_em_documentos.md) — credenciais mascaradas; a troca fica para a etapa 11.
- [LC-20_chaves_estrangeiras_nos_testes.md](core_infra/LC-20_chaves_estrangeiras_nos_testes.md) — Chaves estrangeiras ligadas na suíte; nenhum erro novo na aplicação.
- [LC-93_fuso_horario.md](core_infra/LC-93_fuso_horario.md) — Base única de fuso (ADR-005), adotada em todos os módulos.
- [LC-94_busca_com_acento.md](core_infra/LC-94_busca_com_acento.md) — Todas as buscas em uso ignoram acento e maiúsculas.
- [LC-14_texto_sem_protecao_na_tela.md](core_infra/LC-14_texto_sem_protecao_na_tela.md) — `escapeHtml` protege atributos e é usado em todas as telas apontadas.
- [LC-11_csp_nas_respostas_de_erro.md](core_infra/LC-11_csp_nas_respostas_de_erro.md) — CSP enviada em todas as respostas, inclusive 403, 400 e 500.
- [LC-12_tela_docs_desativada.md](core_infra/LC-12_tela_docs_desativada.md) — `/docs`, `/redoc` e `/openapi.json` desativados.
- [LC-15_pagina_sem_sessao.md](core_infra/LC-15_pagina_sem_sessao.md) — Páginas de detalhe sem sessão levam ao login; a API segue com JSON 401.
- [LC-97_alcance_do_service_worker.md](core_infra/LC-97_alcance_do_service_worker.md) — Service Worker limitado a `/m/`, com remoção do registro antigo.
- [LC-96_cache_do_celular.md](core_infra/LC-96_cache_do_celular.md) — Cache do celular passou a ser usado só sem conexão.
- [LC-13_fonte_com_service_worker.md](core_infra/LC-13_fonte_com_service_worker.md) — Service Worker não intermedeia mais a fonte externa.
- [LC-16_env_example.md](core_infra/LC-16_env_example.md) — Modelo de configuração igual aos padrões reais, com teste.
- [LC-21_versao_da_api.md](core_infra/LC-21_versao_da_api.md) — Versão em um só lugar, conferida com o CHANGELOG por teste.
- [LC-22_banco_padrao_do_run_app.md](core_infra/LC-22_banco_padrao_do_run_app.md) — `run_app.py` usa o mesmo banco padrão da aplicação.
- [LC-23_shared_sem_dependencia_de_modulos.md](core_infra/LC-23_shared_sem_dependencia_de_modulos.md) — `app/shared` não importa mais módulos; `print` trocado por log.
- [LC-24_biblioteca_de_tokens.md](core_infra/LC-24_biblioteca_de_tokens.md) — `python-jose` trocada por `PyJWT`; sessões abertas continuam valendo.
- [LC-25_gravacao_antes_da_tarefa_de_fundo.md](core_infra/LC-25_gravacao_antes_da_tarefa_de_fundo.md) — Anexo gravado antes de agendar o tratamento da imagem.
- [LC-108_permissoes_por_perfil.md](core_infra/LC-108_permissoes_por_perfil.md) — as quatro divergências decididas pelo responsável.
- [LC-114_gravar_com_duas_abas.md](core_infra/LC-114_gravar_com_duas_abas.md) — A tela renova o token e repete a gravação uma vez; a proteção não muda.
- [LC-98_restos_de_desenvolvimento.md](core_infra/LC-98_restos_de_desenvolvimento.md) — Sem mensagens de depuração, aviso em português e janela sem ação repetida.
- [LC-101_limpeza_dos_dados_de_teste.md](core_infra/LC-101_limpeza_dos_dados_de_teste.md) — Apaga só panes e inspeções, com cópia do banco e confirmação.
- [LC-103_repetir_a_carga_inicial.md](core_infra/LC-103_repetir_a_carga_inicial.md) — A carga só cria o que falta; recriar o banco pede confirmação.
- [LC-104_geradores_de_checklist.md](core_infra/LC-104_geradores_de_checklist.md) — Os PDFs saem em `docs/legacy/`.
- [LC-105_sobras_na_raiz.md](core_infra/LC-105_sobras_na_raiz.md) — Sobras removidas do repositório.
- [LC-115_banco_novo_pelas_migrations.md](core_infra/LC-115_banco_novo_pelas_migrations.md) — Banco novo volta a ser criado pelas migrations.
- [RV-08_anexos_dos_testes.md](core_infra/RV-08_anexos_dos_testes.md) — A suíte grava os anexos em pasta temporária.
- [LC-117_campo_so_com_espacos.md](core_infra/LC-117_campo_so_com_espacos.md) — Uma regra única recusa o campo em branco.
- [LC-118_login_fora_de_hora.md](core_infra/LC-118_login_fora_de_hora.md) — Conexão cortada não encerra mais a sessão.
- [LC-05_restauracao_do_r2.md](core_infra/LC-05_restauracao_do_r2.md) — A partida não troca o banco do disco, e o backup é conferido.
- [LC-17_partida_do_servidor.md](core_infra/LC-17_partida_do_servidor.md) — Ambiente repassado ao aplicativo e pacotes só na imagem.
- [LC-18_endereco_atras_do_proxy.md](core_infra/LC-18_endereco_atras_do_proxy.md) — Endereço real de quem acessa, atrás do nginx.
- [LC-19_limpezas_uma_vez.md](core_infra/LC-19_limpezas_uma_vez.md) — Limpezas em um processo só.

### 8. `auditorias_relatorios/` (Pareceres Técnicos e Relatórios de Auditoria Externa)
#### Achados Específicos Resolvidos (`achado_*`)
- [achado_3_1_nameerror_duplicidade_calendario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_3_1_nameerror_duplicidade_calendario.md)
- [achado_3_2_bypass_csrf_non_prod.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_3_2_bypass_csrf_non_prod.md)
- [achado_3_3_refresh_token_logout.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_3_3_refresh_token_logout.md)
- [achado_4_1_token_replay_attack.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_4_1_token_replay_attack.md)
- [achado_4_2_privacidade_eventos_particulares.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_4_2_privacidade_eventos_particulares.md)
- [achado_4_3_limite_notes_calendario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_4_3_limite_notes_calendario.md)
- [achado_5_1_status_aeronave_inspecao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_5_1_status_aeronave_inspecao.md)
- [achado_5_2_heranca_vencimentos_ajuste.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_5_2_heranca_vencimentos_ajuste.md)
- [achado_5_3_rastreabilidade_instalacao_usuario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_5_3_rastreabilidade_instalacao_usuario.md)
- [achado_6_1_transacoes_service.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_6_1_transacoes_service.md)
- [achado_6_2_singleton_r2_storage.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_6_2_singleton_r2_storage.md)
- [achado_7_1_fallback_pipeline_imagem.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_7_1_fallback_pipeline_imagem.md)
- [achado_7_2_dos_range_calendario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_7_2_dos_range_calendario.md)
- [achado_7_3_soft_delete_calendario.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_7_3_soft_delete_calendario.md)
- [achado_8_2_excecoes_storage_transacao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_8_2_excecoes_storage_transacao.md)
- [achado_8_3_fallback_python_magic.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_8_3_fallback_python_magic.md)
- [achado_8_4_fila_expurgo_assincrona.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/achado_8_4_fila_expurgo_assincrona.md)

#### Auditoria Fable 5 (`fable5_*`)
- [fable5_etapa3.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_etapa3.md)
- [fable5_etapa4.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_etapa4.md)
- [fable5_etapa5.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_etapa5.md)
- [fable5_planejamento_revisao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_planejamento_revisao.md)
- [fable5_prompt.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_prompt.md)
- [fable5_relatorio_auth_seguranca.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_relatorio_auth_seguranca.md)
- [fable5_relatorio_core_bootstrap.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_relatorio_core_bootstrap.md)
- [fable5_relatorio_equipamentos_services.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_relatorio_equipamentos_services.md)
- [fable5_relatorio_panes_service.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_relatorio_panes_service.md)
- [fable5_relatorio_vencimentos_inspecoes.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/fable5_relatorio_vencimentos_inspecoes.md)

#### Pareceres e Sínteses de Auditorias
- [auditoria_lista_bugs.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/auditoria_lista_bugs.md)
- [auditoria_resumo_lista_bugs.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/auditoria_resumo_lista_bugs.md)
- [parecer_codex.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/parecer_codex.md)
- [parecer_opus.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/parecer_opus.md)
- [relatorio_claude.ctx](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/relatorio_claude.ctx)
- [relatorio_claude.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/relatorio_claude.md)
- [relatorio_explicacao.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/relatorio_explicacao.md)
- [relatorio_final_resumo.md](file:///c:/Users/brgar/Projetos/SAA29/docs/backlog/resolvidos/auditorias_relatorios/relatorio_final_resumo.md)

### 9. `modulo_oficinas/` (Duas oficinas: BET e BEI)
- [etapa_1_estrutura.md](modulo_oficinas/etapa_1_estrutura.md) — Cadastro de oficinas, acesso por oficina na conta, escopo, varredura de rotas, banco de teste e 42 capítulos ATA.
- [etapa_2_panes.md](modulo_oficinas/etapa_2_panes.md) — Código por oficina, pane em conjunto, mudança de oficina, etiquetas e pendência da outra oficina na Frota.
- [etapa_3_vencimentos_inventario.md](modulo_oficinas/etapa_3_vencimentos_inventario.md) — Oficina no P/N, aviso por tipo de controle, planilhas do SILOMS por oficina e horas de voo com histórico.
- [etapa_4_inspecoes.md](modulo_oficinas/etapa_4_inspecoes.md) — Tarefas por oficina, abertura para uma ou duas, "Finalizar" por oficina, Ordem e checklist de cada uma.
- [etapa_5_pedidos_dashboard_ciencia.md](modulo_oficinas/etapa_5_pedidos_dashboard_ciencia.md) — Oficina do pedido pelo P/N, vencimentos do Calendário, partes no Dashboard e Ciência por oficina.
- [etapa_6_telas.md](modulo_oficinas/etapa_6_telas.md) — Seletor "Ambas, BET, BEI", nomes, ativação de oficina e teste de vazamento em todas as rotas.
- [etapa_7_servidor.md](modulo_oficinas/etapa_7_servidor.md) — Correções de servidor (LC-05, LC-17, LC-18 e LC-19) e ensaio da limpeza dos registros de teste.
- [etapa_8_carga.md](modulo_oficinas/etapa_8_carga.md) — Programa de carga da Elétrica, com prévia, erros por linha e gravação tudo ou nada.

### Etapa 13 (celular)
- [LC-09_previa_da_foto_no_celular.md](modulo_panes/LC-09_previa_da_foto_no_celular.md) — Prévia aparece sem afrouxar a CSP.
- [LC-56_data_prorrogada_no_celular.md](modulo_vencimentos/LC-56_data_prorrogada_no_celular.md) — Item prorrogado mostra a data nova e a original.
- [LC-92_manuais_no_celular.md](modulo_publicacoes/LC-92_manuais_no_celular.md) — No celular, volta para a Linha de Voo no lugar do cabeçalho.
- [LC-95_estocada_no_celular.md](modulo_aeronaves/LC-95_estocada_no_celular.md) — Estocada tem contador e filtro próprios.
- [LC-109_instalar_pelo_celular.md](modulo_inventario/LC-109_instalar_pelo_celular.md) — Oferece todo item sem instalação ativa.
- [LC-121_trocar_sn_pelo_celular.md](modulo_inventario/LC-121_trocar_sn_pelo_celular.md) — Instala e troca pelo S/N da plaqueta, mesmo não cadastrado.
- [LC-122_manuais_na_pane_do_celular.md](modulo_publicacoes/LC-122_manuais_na_pane_do_celular.md) — A pane lista o FIM e os manuais do seu sistema.
- [LC-123_solucao_abaixo_da_descricao.md](modulo_panes/LC-123_solucao_abaixo_da_descricao.md) — Solução logo abaixo da descrição; o botão segue por último.
- [LC-119_foto_do_celular.md](modulo_panes/LC-119_foto_do_celular.md) — Aceita até 5 MB, comprime de verdade e avisa quando passa.
- [LC-124_anexar_da_galeria.md](modulo_panes/LC-124_anexar_da_galeria.md) — No celular, "Tirar foto" ou "Anexar imagem" da galeria.
- [LC-120_titulos_legiveis_no_celular.md](modulo_mobile/LC-120_titulos_legiveis_no_celular.md) — As telas do celular ficam fixas no tema escuro.
