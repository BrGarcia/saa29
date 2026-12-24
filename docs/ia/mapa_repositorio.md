# repo_map

root:
- app/: source_code
- data/: runtime_or_input_data
- docs/: official_docs
- migrations/: alembic_history
- scripts/: ops_bootstrap_seed_maintenance_manuais
- static/: leftover_not_used (real: app/web/static)
- templates/: leftover_not_used (real: app/web/templates)
- tests/: automated_tests
- uploads/: leftover (real: var/uploads)
- var/: runtime_storage

app:
- bootstrap/: config,database,dependencies,create_app,tasks,events
- modules/auth/: auth_users_jwt_refresh_blacklist
- modules/aeronaves/: aircraft_crud_status
- modules/panes/: pane_flow_attachments_responsaveis_export
- modules/equipamentos/: catalog_slots_physical_items_inventory_xlsx_import_audit_export
- modules/vencimentos/: temporal_intelligence_maintenance_rules_extensions
- modules/inspecoes/: integrated_backend_active_with_task_catalog_decoupling_export_pdf
- modules/calendario/: calendar_events_api_and_business_logic_dpe_aggregation_safe_tz_sorting
- modules/publicacoes/: avulsas (BO,BS,NPO,BT) crud_anexos_aplicabilidade
- modules/manuais/: engine_from_manuais_a29 (leitura_pdf,varredura,indice,links,busca,falhas,service,comum,router) + por_militar (models,pessoal,router_pessoal) + atualizacao (origem,atualizacao,copia_r2,trava,router_atualizacao)
- modules/dashboard/: consolidated_operational_metrics_and_summary
- modules/pedidos/: standalone_pedido_lifecycle
- modules/encarregado/: change_acknowledgement
- shared/contracts.py: AeronaveLookupProtocol (unused)
- shared/exporter.py: generic_csv_and_xlsx_report_generator
- shared/core/: enums,helpers,storage,validators,limiter,exceptions
- shared/middleware/: security (CSP and headers), csrf
- shared/services/image/: image_processing_pipeline (validator,converter,resizer,optimizer,pipeline)
- bootstrap/config/: split_config_package (__init__.py=app_settings, image.py=image_pipeline_constants)
- web/pages/: router.py (desktop), mobile_router.py (/m/)
- web/templates/: one_per_page + panes/, inspecoes/, manuais/, publicacoes/, mobile/
- web/static/js/: app, auth_check, aeronaves, calendario, configuracoes, configuracoes_inventario, dashboard, efetivo, encarregado, inspecao_detalhe, inspecoes, inventario, login, panes_detalhe, panes_lista, pedidos, publicacoes_avulsas, vencimentos, mobile/*_mobile, pdfjs/
- web/static/css/: index.css,manuais.css,manuais_visualizador.css,mobile.css
- web/static/js/manuais/: moldura,integracao,impressao,referencias,lado,busca,pessoal,anotacoes,atualizar
- web/static/vendor/pdfjs/: visualizador_oficial_6.5.438 (nao_editar)

app/modules/publicacoes:
- __init__.py: passive_package
- models.py: PublicacaoAvulsa,PublicacaoAvulsaAnexo,PublicacaoAvulsaAeronave
- schemas.py: pydantic_contracts
- avulsas.py: crud_vigencia_substituicao_anexos_busca
- router.py: api_and_attachment_endpoints

app/modules/inspecoes:
- __init__.py: passive_package
- models.py: TipoInspecao,TarefaCatalogo,TarefaTemplate,Inspecao,InspecaoTarefa
- schemas.py: local_status_enums,pydantic_contracts
- service.py: business_rules_crud_instantiation_completion_extras_audit
- pdf_service.py: reportlab_pdf_generator_for_inspection_orders_and_checklists
- router.py: api_router_fully_registered_and_bootstrapped

app/modules/calendario:
- __init__.py: passive_package
- models.py: EventType,CalendarEvent (with UTCDateTime decorator)
- schemas.py: pydantic_contracts
- service.py: business_logic_dpe_aggregation_safe_tz_sorting
- router.py: api_router

app/modules/pedidos:
- __init__.py: passive_package
- models.py: Pedido (unidirectional relationships to Aeronave/Usuario, no back_populates)
- schemas.py: pydantic_contracts (FiltroPedido,PedidoCreate,PedidoUpdate,PedidoCancelar,PedidoOut,PedidoResumo)
- service.py: business_rules_manual_unique_number_crud_lifecycle_soft_delete
- router.py: api_router_full_crud_plus_atender_cancelar_restaurar_export

app/modules/encarregado:
- models.py: EncarregadoCiencia
- service.py: aggregates_recent_changes_from_other_modules
- router.py: /api/v1/encarregado (pendentes, ciencia)

scripts:
- run_app.py, init_local.py, start.sh (container entrypoint)
- backup_r2.py: r2_backup
- db/init_db.py: bootstrap_admin_frota
- seed/seed.py: single_seed_entrypoint (calls seed_*.py)
- maintenance/: r2_manager, reset_admin, sanear_identificadores_equipamentos, limpar_dados_producao
- manuais/: varrer, r2 (copia), operar (chamado pelo servidor)
- gerar_pdf_checklist_delineamento.py, gerar_pdf_checklist_liberacao_eexd.py
- DANGER: init_local.py (drops all), maintenance/limpar_dados_producao.py (deletes panes and inspections); both ask for a typed word

tests:
- unit/: per_module_behavior
- integration/: mobile
- manuais/: motor_e_telas_de_manuais_com_pdfs_sinteticos; navegador/ usa Chrome via Playwright (opcional)
- security/: auth, csrf, refresh_token, panes, publicacoes_xss, exporter_injection
- architecture/: layering_and_quality_rules
- test_calendario.py, test_exporter.py

docs:
- architecture/: Database.md, RBAC.md, overview.md, referencia-api.md, adr/ (ADR-001..004)
- core/: source_of_truth_specs (SRS.md, SPECS.md)
- ia/: ai_context_layer (CTX.md, *.ctx files, glossario.md, mapa_repositorio.md, prompts_base.md, prompt_codex.md)
- summaries/: condensed_human_docs (PROJECT_SUMMARY.md, SRS_SUMMARY.md, SPECS_SUMMARY.md, MODEL_DB_SUMMARY.md)
- guides/: development, tests, security, r2
- methodology/: NEXT, CSP, CHANGELOG, ESTADO_ATUAL_E_FUTURO, merge_main
- backlog/: achados_leitura_completa_2026-12.md, modulo_publicacoes/, modulo_display/, modulo_whatsapp/, resolvidos/

ignore_likely:
- .venv/
- __pycache__/
- .pytest_cache/
- .mypy_cache/
- .ruff_cache/
- generated_db_files
- runtime_logs
