# SPECS_SUMMARY
- Backend: FastAPI, SQLAlchemy (Async), Pydantic v2, Alembic.
- Banco: somente SQLite, por decisão definitiva (RN-14).
- Frontend: Jinja2, CSS (Design System Vanilla), JS (Modules, CSP compliant).
- Auth: JWT HS256, Refresh Token Rotation, Blacklist (persisted).
- Inspeções: Catálogo desacoplado, snapshot de tarefas na abertura, cálculo automático de DPE.
- Imagens: conversão, redução e otimização em `app/shared/services/image`.
- Manuais: índice FTS5 único em `var/manuais/indice`, fora do Alembic; visualizador oficial do PDF.js em moldura. Anexos das panes em `<canvas>`.
- Datas: gravadas em UTC, decididas e exibidas em `APP_TIMEZONE`.
- Inventário: importação XLSX em duas etapas, conferência com o SILOMS sem gravar e auditoria de dados mestres.
