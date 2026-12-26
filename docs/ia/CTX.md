# ctx

meta:
- sync_date: 2026-12-24 (checked against app/, module by module)
- mode: machine
- format: kv_short
- truth: code_first, then official_docs; docs/ia is a summary

project:
- name: SAA29
- type: web_monolith_modular
- domain: panes, inspecoes, vencimentos e inventario da frota A-29; manuais, pedidos, calendario e ciencia como apoio
- purpose: day_to_day control of one squadron; SILOMS is the official FAB system
- version: 1.5.0 (changes since then are under "Não lançado" in docs/methodology/CHANGELOG.md)
- status: all_modules_delivered; corrections stages 0..11 done; 12 (hosting) and 13 (mobile) postponed
- test_status: 1274 collected (1273 passed, 1 skipped) + 78 browser tests; ruff_clean
- db_state: 41 tables, 57 migrations, alembic head b2d9f4a6c731

operational_constraints:
- active_database_in_use: true (saa29_local.db)
- preserve_current_database: mandatory; preserve_existing_panes: mandatory
- before_any_db_schema_or_data_change: backup_original_database and test on a copy
- merge_main_policy: docs/methodology/merge_main.md; ask for manual db backup confirmation first
- hosting: inactive since 2026-12; localhost_only; do_not_propose_deploy; .github/workflows/deploy.yml only runs by hand
- never_run_on_active_db:
  - scripts/init_local.py (drops all)
  - scripts/maintenance/limpar_dados_producao.py (deletes panes and inspections; only the user runs it)
  - scripts/seed/seed.py (test data)
  - scripts/maintenance/r2_manager.py restore --substituir (replaces the db with the R2 copy, which is old), and backup (replaces the R2 copy)
- never_delete_without_user_ok: var/publicacoes (old PDFs, not used by the app)
- manuais_a29: independent project; SAA29 reads only var/manuais; no PDF or manual text in Git
- preference: small staff; choose the most practical option; do not add role locks nobody asked for
- mobile (/m/): postponed; do not spend effort now

stack:
- backend: python_3.12, fastapi, sqlalchemy_2_async, pydantic_v2, alembic
- db: sqlite_aiosqlite only (RN-14; reject postgresql)
- auth: PyJWT, passlib_bcrypt, slowapi
- frontend: jinja2, vanilla_js, css; no build step
- pdf: reportlab (emit), pikepdf+pypdfium2+pdfplumber (read manuals), pdf.js (show); PyMuPDF forbidden (AGPL)
- storage: local_or_r2
- export: openpyxl_xlsx, csv_utf8_bom
- decision: stay on Python (Node.js migration discarded 2026-12-22)

entrypoints:
- app: app/bootstrap/main.py
- run_local: python scripts/run_app.py
- db_init: python scripts/db/init_db.py (creates only what is missing)
- manuals_index: python -m scripts.manuais.varrer
- manuals_r2_copy: python -m scripts.manuais.r2 enviar|baixar
- tests: pytest tests -q; ruff check .

runtime:
- transaction: get_db commits at request end, rolls back on error
- background: expired tokens cleanup (1 h); attachments stuck over 30 min in processing become ERRO (15 min); recovery of an interrupted manuals update (startup); R2 backup 120 s after the last write and at shutdown (only STORAGE_BACKEND=r2 + bucket)
- timezone: stored in UTC; decided and shown in APP_TIMEZONE (ADR-005); use app/shared/core/tempo.py, hojeLocalIso() and dataLocalIso()

where_to_look:
- modules: modules.ctx; tables: db.ctx; routes: api.ctx; flows: flows.ctx; rules (single list): rules.ctx
- permissions: docs/architecture/RBAC.md
- csp: docs/methodology/CSP.md (never relax)
- defects: docs/backlog/achados_leitura_completa_2026-12.md (LC-01..LC-118; solutions in section 18)
- stage_status: docs/backlog/correcoes/NEXT_CORRECOES.md; next: docs/methodology/NEXT.md

current_focus:
- two_workshops: code ready in feature/oficinas-bet-bei, waiting user validation; open items: docs/backlog/oficinas/PENDENCIAS.md
- open_defects: LC-09, LC-56, LC-92, LC-95, LC-109 (mobile); RV-04 (docs/backlog/revisao_dos_achados_2026-12-23.md)
- waiting_user: fate of var/publicacoes; real SILOMS sheet for a test (does not block); git history cleanup before final launch (LC-106)
- planned_v2: read-only query API and Claude connector (docs/backlog/Melhorias Futuras/api_consulta_claude.md)
- fix_workflow: one branch per stage from development; fix, test, docs/backlog/resolvidos/<modulo>/LC-XX_*.md, update achados; merge to development only after user validation

known_behaviors:
- controle_vencimentos.status is not_for_display (use vencimentos.service.calcular_status_vencimento or listar_situacoes)
- install and removal do not change the item status; an item is free when it has no active instalacao (mobile list still wrong: LC-109)
- account_lockout is off with APP_ENV=development
- /docs, /redoc and /openapi.json are disabled
- cleanups and R2 backup run in every process (LC-19): one worker until fixed
