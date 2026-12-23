# ctx

meta:
- sync_date: 2026-12-22
- docs_structure: reorganized and cleaned (core/, guides/, backlog/, summaries/, ia/*.ctx)
- mode: machine
- format: kv_short
- truth: official_docs_first

project:
- name: SAA29
- type: web_monolith_modular_ddd
- domain: panes_aeronaves_inventario_a29_publicacoes_pedidos
- status: architecture_stabilized_ddd_active
- version: 1.5.0
- test_status: 877_collected (874 passed, 3 skipped), ruff_clean
- db_state: active_db_preserve (alembic head c7f3a1e84d62, 50 migrations)

operational_constraints:
- active_database_in_use: true
- fine_tuning_phase: true
- preserve_current_database: mandatory
- preserve_existing_panes: mandatory
- before_any_db_schema_or_data_change: backup_original_database
- avoid_reset_or_reseed_on_active_database: true
- merge_main_policy: mandatory_follow_docs/methodology/merge_main.md
- seed_execution_env: local venv (VPS and docker hosting inactive since 2026-12)
- never_run: scripts/maintenance/limpar_dados_producao.py (destructive, LC-101)
- hosting: inactive; localhost_only; do_not_propose_deploy

stack:
- backend: fastapi
- orm: sqlalchemy_async
- validation: pydantic_v2
- migrations: alembic
- db_default: sqlite_aiosqlite
- db_policy: sqlite_only (RN-14; reject postgresql)
- frontend: jinja2_vanilla_js_css
- storage: local_or_r2
- export: openpyxl_csv_utf8_bom

entrypoints:
- app: app/bootstrap/main.py
- run_local: scripts/run_app.py
- db_init: scripts/db/init_db.py
- db_seed: scripts/seed/seed.py (single entry point; never on active db)
- indexar_acervo: scripts/publicacoes/indexar.py
- publicar_edicao: scripts/publicacoes/publicar.py
- varrer_manuais: python -m scripts.manuais.varrer
- copia_manuais_r2: python -m scripts.manuais.r2 enviar|baixar

domains:
- auth: usuarios, token_blacklist, token_refresh
- efetivo: no_module; unavailability = calendar_events of the day (GET /api/v1/calendario/indisponiveis)
- aeronaves: cadastro, status (DISPONIVEL, INDISPONIVEL, ESTOCADA, INATIVA, INSPEÇÃO), toggle_status
- panes: pane (FK sistema_ata_id), sistemas_ata (Lookup), anexo, responsavel, soft_delete, restore, export_csv_xlsx
- equipamentos: modelo (PN), slot (ordem_exibicao, ativo), item (SN), instalacao, inventario, import_xlsx (preview_token 15min), auditoria_dados_mestres, export_csv_xlsx
- vencimentos: tipo_controle, periodicidade_pn, matriz_vencimentos, prorrogacoes, execucoes_vencimento_historico (append_only)
- configuracoes: admin_only_page (frota, equipamentos, inventario, vencimentos, efetivo, inspecoes, publicacoes, calendario)
- inspecoes: integrated_fully_active (tipos_inspecao,tarefas_catalogo,tarefas_template,inspecoes,inspecao_tarefas,export_csv_xlsx)
- calendario: p0_p5_active (event_types,calendar_events,rbac_censorship,frontend_ui,write_modal,inspecoes_dpe_aggregation,safe_tz_sorting)
- manuais: web_active /manuais (catalogo,leitura,links,referencias,lado_a_lado,busca,falhas_fim,revisoes,impressao,favoritos,historico,anotacoes por militar,atualizacao do acervo Enc/Insp/Adm) substitui publicacoes na 10.6
- publicacoes: m0_m4_web_active (manuais_edicoes,manuais_documentos,manuais_fim_map,publicacoes_avulsas,publicacoes_favoritos,publicacoes_upload_jobs,fts5_search,explorador_tree,pdf_viewer_canvas)
- pedidos: standalone_active (numero_pedido manual_entry unique — user-typed FAB order number, aeronave_id FK only, part_number/nomenclatura as free text, tipo NORMAL/EMERGENCIA, status PENDENTE/ATENDIDO/CANCELADO, soft_delete, restore, export_csv_xlsx) — decoupled from equipamentos/vencimentos by design (v2.0), atender is administrative-only (no writes to instalacoes/inventario)
- encarregado: ciencia_de_alteracoes (PANES, INSPECAO, INVENTARIO, VENCIMENTOS; 90 dias; GET all, POST/DELETE Enc/Adm)
- shared/image_pipeline: service_layer_for_image_processing (validator,converter,resizer,optimizer,pipeline)
- shared/contracts: AeronaveLookupProtocol (declared, not used by any module)
- shared/exporter: generic_csv_xlsx_report_generator (gerar_csv, gerar_xlsx)

auth_state:
- access_token: jwt_hs256
- refresh_token: persisted_rotated
- transport: authorization_header_or_cookie_saa29_token
- roles: ADMINISTRADOR, ENCARREGADO, INSPETOR, MANTENEDOR

core_rules:
- RN-01: pane_requires_aeronave
- RN-02: pane_default_status_ABERTA
- RN-02b: sistema_ata_id_optional_but_standardized_lookup
- RN-03: only_open_pane_can_be_edited
- RN-04: conclude_sets_data_conclusao
- RN-05: empty_desc_becomes_AGUARDANDO_EDICAO
- RN-06: permissions_per_route: docs/architecture/RBAC.md
- RN-07: mantenedor_only_self_assign
- RN-12: controle_association_propagates_to_existing_items
- RN-13: periodicidade_meses_defined_per_modelo_controle_pair
- RN-V01: execucao_desativa_prorrogacao_ativa (RN-14 in rules.ctx = sqlite_only)
- RN-I01: abrir_inspecao_instancia_tarefas_template (only active catalog tasks; type without tasks = warning, not blocked)
- RN-I02: concluir_inspecao_exige_tarefas_obrigatorias_resolvidas
- RN-I03: primeira_tarefa_resolvida_muda_status_para_EM_ANDAMENTO
- RN-I04: tarefa_CONCLUIDA_exige_executor_e_data_execucao (any role executes; executado_por may be another user, lancado_por = session user)
- RN-I05: inspecao_CONCLUIDA_ou_CANCELADA_nao_editavel
- RN-I07: bloqueia_duplicidade_ativa_por_aeronave_tipo
- RN-I08: tarefas_extras_manuais_via_frontend_completed
- RN-I09: auditoria_checklist_coluna_atualizacao_trigrama_completed
- RN-I10: desacoplamento_tarefas_catalogo_global_completed
- RN-I11: DPE_calculada_pela_maior_duracao_dos_tipos (DPE = inicio + max_duracao_tipos, permite override manual)
- RN-I12: captura_auditoria_trigrama_persistente_na_inspecao (aberto_por_trigrama, concluido_por_trigrama, cancelado_por_trigrama + data_cancelamento)
- RN-P01: fts5_search_isolated_by_edition_catalog (catalog.<rotulo>.db resolved by VIGENTE status)
- RN-P02: upload_job_single_flight_lock (max 1 active job: ENVIANDO, AGUARDANDO_PROCESSAMENTO or PROCESSANDO)
- RN-P03: zip_security_validation (zip_slip_containment_check, zip_bomb_ratio_entry_limits, extension_allowlist)
- RN-P04: edition_activation_restricted_to_admin (Inspetor and Admin can upload; only Admin can activate)
- RN-D01: dashboard_tactical_override (Active Inspection status overrides persisted aircraft status)
- RN-A02: admin_password_reset_authorized (Admins can reset passwords for other users)
- RN-PED01: pedido_requires_valid_aeronave_id (404 if not found)
- RN-PED02: numero_pedido_informed_by_user_unique (collision -> 409)
- RN-PED03: emergencia_requires_numero_emergencia (NORMAL forces numero_emergencia=NULL server-side)
- RN-PED04: status_transitions_only_from_PENDENTE (ATENDIDO/CANCELADO are terminal, invalid transition -> 409)
- RN-PED05: atender_is_administrative_only (marks status+data_atendimento+atendido_por_id, never writes instalacoes/inventario)
- RN-PED06: cancelar_requires_motivo_cancelamento (min 1 char, mandatory)

current_focus:
- docs_synced: 2026-12-22 (full code reading, module by module)
- defects_registry: docs/backlog/achados_leitura_completa_2026-12.md (LC-01..LC-114; progress in section 18)
- fix_plan: docs/backlog/correcoes/ROADMAP_CORRECOES.md (by module, one stage at a time); status: docs/backlog/correcoes/NEXT_CORRECOES.md
- fix_workflow: one branch per stage from development (fix/etapa-NN-*); per finding: fix, test, resolvidos/<modulo>/LC-XX_*.md, update achados; merge to development only after user validation
- csp: zero_inline_scripts_confirmed; pending LC-09; never_relax_policy
- pending_user_decisions: see ROADMAP_CORRECOES.md, stages 8+ (rbac_divergences LC-108 decided)
- stack_decision: stay on Python (Node.js migration discarded 2026-12-22)
- branch_state: development ahead of origin/main only by siloms inventory check, upload resume, cancel fix and docs (always compare with origin/main); merge requires manual db backup confirmation
- next: docs/methodology/NEXT.md

known_behaviors:
- controle_vencimentos.status is not_for_display (always use vencimentos.service.calcular_status_vencimento / listar_situacoes)
- publish_edition: use CLI with acervo already in final dir until LC-01 fixed
- test_suite_runs_with_foreign_keys_off (LC-20)
- single_process_only (LC-06)
