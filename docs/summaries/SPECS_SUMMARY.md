# SPECS_SUMMARY
- Backend: FastAPI, SQLAlchemy (Async), Pydantic v2, Alembic.
- Banco: somente SQLite, por decisão definitiva (RN-14).
- Frontend: Jinja2, CSS (Design System Vanilla), JS (Modules, CSP compliant).
- Auth: JWT HS256, Refresh Token Rotation, Blacklist (persisted).
- Inspeções: Catálogo desacoplado, snapshot de tarefas na abertura, cálculo automático de DPE.
- Imagens: conversão, redução e otimização em `app/shared/services/image`.
- Publicações: índice FTS5 por edição, fora do Alembic; PDF em `<canvas>` com PDF.js.
- Inventário: importação XLSX em duas etapas e auditoria de dados mestres.
