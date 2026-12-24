# ia_docs_index

meta:
- purpose: low_token_machine_context
- scope: summary of the code and of the official docs
- last_check_against_code: 2026-12-24
- rule: on conflict the code wins; then docs/architecture, docs/core, docs/methodology; fix the outdated file

read_order:
- 1: CTX.md
- 2: rules.ctx, modules.ctx, db.ctx, api.ctx, flows.ctx
- 3: resumo_seguranca.md, docs/methodology/CSP.md
- 4: mapa_repositorio.md, glossario.md

files:
- CTX.md: project_state, constraints, current_focus
- modules.ctx: modules and dependencies
- flows.ctx: core_flows
- api.ctx: routes_and_permissions_summary
- rules.ctx: business_and_access_rules (single list)
- db.ctx: tables
- dashboard.ctx: dashboard_module
- resumo_seguranca.md: security_controls
- mapa_repositorio.md: path_map
- glossario.md: domain_terms
- prompts_base.md: short_prompts
- prompt_codex.md: full_review_prompt

update_policy:
- when: change in code behavior, route, permission, table, security control or path
- keep: short, one fact in one file, no history (history goes to CHANGELOG and docs/backlog/resolvidos)
- numbers_to_refresh: tests, migrations, alembic head, tables (CTX.md, db.ctx)

checks:
- head: python -m alembic heads
- tables_and_columns: docs/architecture/Database.md
- routes: app/modules/*/router*.py and app/web/pages/*.py
