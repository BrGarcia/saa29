# NEXT.md — Situação e próximos passos

> **Atualizado em:** 22/12/2026 · **Versão:** 1.5.0 · **Branch de trabalho:** `development`
> **Ambiente:** VPS e hospedagem inativas. O trabalho segue apenas em `localhost`.

## 1. Situação

| Frente | Situação |
|---|---|
| Panes, aeronaves, efetivo, vencimentos, inspeções, calendário e dashboard | Entregues |
| PDFs da Ordem de Inspeção e do checklist | Entregues |
| Importação de inventário por planilha | Entregue; falta testar com planilha real |
| Conferência do inventário com o SILOMS | Entregue na `development`; falta testar com planilha real |
| Mobile (`/m/`) | Entregue, sem teste em aparelho físico |
| Pedidos | Entregue |
| Ciência do encarregado | Entregue |
| Publicações e FIM | Entregue. A publicação pela tela tem defeito grave (LC-01) |
| Gestão de slots e itens com auditoria | Entregue |
| Tela para TV e tablet, WhatsApp, scanner de QR Code | Não iniciados |

**Qualidade:** 877 testes (874 passam, 3 pulados), `ruff` limpo, 43 migrations em cadeia linear. A leitura completa do código, em dezembro de 2026, encontrou defeitos que a suíte não pega.

## 2. Próximas tarefas

1. **Corrigir os achados da leitura completa**, por módulo e uma etapa por vez. A situação está em [`NEXT_CORRECOES.md`](../backlog/correcoes/NEXT_CORRECOES.md) e o plano em [`ROADMAP_CORRECOES.md`](../backlog/correcoes/ROADMAP_CORRECOES.md).
2. **Fazer o merge na `main`** (faltam a conferência com o SILOMS, a retomada do envio de edições, a correção do botão Cancelar e a documentação), seguindo [`merge_main.md`](merge_main.md).

**Decisão de 22/12/2026:** o sistema continua em Python. A migração para Node.js não será feita.

## 3. Como rodar

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
pip install -r requirements-dev.txt
copy .env.example .env
python -m alembic upgrade head
python scripts/db/init_db.py
python scripts/run_app.py
```

O banco local tem dados reais. Copie o arquivo `saa29_local.db` antes de migrar e não recarregue seeds sobre ele.
