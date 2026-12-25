# repo_map
# checked on 2026-12-24

root:
- app/: source_code
- config/manuais/: categorias.toml, impressao.toml (manuals catalog and print notice)
- docs/: documentation
- migrations/: alembic
- scripts/: run, seed, maintenance, manuals
- tests/: automated_tests
- var/: runtime (out of Git): manuais/{acervo,indice,preparo,substituidos,atualizacoes}, uploads, logs, tmp
- var/publicacoes/: PDFs of the old module; not used by the app; do not delete without user ok
- uploads/: attachments folder when UPLOAD_DIR=uploads, as in this machine's .env (default is var/uploads). Holds the real attachments among old test files: do not delete
- data/, static/: empty leftovers, out of Git
- saa29_local.db: active database, out of Git
- files: requirements.txt, requirements-dev.txt, alembic.ini, pytest.ini, ruff.toml, jsconfig.json, gunicorn_conf.py, Dockerfile, docker-compose.yml, .env.example
- .github/workflows/: ci.yml (ruff + pytest), deploy.yml (manual only)

app/bootstrap: main.py, events.py, tasks.py, database.py, dependencies.py, seed.py, config/__init__.py (settings), config/image.py

app/modules (models, schemas, service, router, except as noted):
- aeronaves, calendario, encarregado, panes, pedidos, vencimentos
- auth: + roles.py, security.py
- dashboard: no models
- equipamentos: + oficina, xlsx_service, conferencia_service, auditoria_service, part_number
- inspecoes: + pdf_service
- publicacoes: avulsas.py instead of service.py
- manuais: see modules.ctx

app/shared: core/, middleware/, services/image/, exporter.py, contracts.py (OficinaDoPnLookup: pedidos -> equipamentos)

app/web:
- pages/: router.py (desktop), mobile_router.py (/m)
- templates/: one per page; panes/, inspecoes/, manuais/, publicacoes/avulsas.html, mobile/
- static/js/ shared: app (apiFetch, escapeHtml, dates), auth_check, paginacao, panes_comum, inspecoes_comum, pdf_anexo, situacao_efetivo
- static/js/ per page: aeronaves, calendario, conferencia_siloms, configuracoes, configuracoes_inventario, dashboard, efetivo, encarregado, horas_voo, inspecao_detalhe, inspecoes, inventario, login, panes_detalhe, panes_lista, pedidos, publicacoes_avulsas, vencimentos
- static/js/manuais/: anotacoes, atualizar, busca, impressao, integracao, lado, moldura, pessoal, referencias
- static/js/mobile/: *_mobile
- static/css/: index, conferencia_siloms, manuais, manuais_visualizador, mobile
- static/js/pdfjs/ (attachments) and static/vendor/pdfjs/ (official viewer): third party, do not edit
- static/sw.js: service worker, only /m/

scripts:
- run_app.py, init_local.py (DANGER), start.sh (container), backup_r2.py
- db/init_db.py, seed/seed.py (calls seed_*.py)
- maintenance/: r2_manager (restore --substituir is DANGER), reset_admin, sanear_identificadores_equipamentos, limpar_dados_producao (DANGER)
- manuais/: varrer, r2, operar (called by the server)
- oficinas/: banco_teste (test copy), carga (initial load from spreadsheets: planilhas_carga reads, gravacao_carga writes), registros_teste
- gerar_pdf_checklist_delineamento.py, gerar_pdf_checklist_liberacao_eexd.py

tests:
- unit/ (37 files + 5 in shared/services/image), security/ (9), architecture/ (5), integration/ (1), test_calendario.py, test_exporter.py
- manuais/ (21; PDFs made on the fly), manuais/navegador/ (8; Chrome by Playwright, optional)

docs:
- architecture/: overview, Database, referencia-api, RBAC, adr/ (001 to 006)
- core/: SRS, SPECS | summaries/ | tdd/ | manual/ | guides/
- methodology/: NEXT, ESTADO_ATUAL_E_FUTURO, CHANGELOG, CSP, merge_main
- backlog/: achados_leitura_completa_2026-12, revisao_dos_achados_2026-12-23, correcoes/, Melhorias Futuras/, modulo_*/, resolvidos/
- ia/: this folder
- history, not current: legacy/, backlog/resolvidos/, backlog/00_mapa_arquitetural.md, MIGRACAO_NODEJS_ESPECIFICACAO.md, relatorio_seguranca.md

ignore: .venv, __pycache__, .pytest_cache, .ruff_cache, htmlcov
