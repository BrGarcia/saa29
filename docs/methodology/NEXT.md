# NEXT.md — Situação e próximos passos

> **Atualizado em:** 24/12/2026 · **Versão:** 1.5.0 · **Branch de trabalho:** `development`
> **Ambiente:** VPS e hospedagem inativas. O trabalho segue apenas em `localhost`.

## 1. Situação

| Frente | Situação |
|---|---|
| Panes, aeronaves, efetivo, vencimentos, inspeções, calendário e dashboard | Entregues |
| PDFs da Ordem de Inspeção e do checklist | Entregues |
| Importação de inventário por planilha | Entregue; falta testar com planilha real |
| Conferência do inventário com o SILOMS | Entregue; falta testar com planilha real |
| Mobile (`/m/`) | Entregue, sem teste em aparelho físico. Cinco defeitos na etapa 13, adiada |
| Pedidos | Entregue |
| Ciência do encarregado | Entregue |
| Manuais e FIM (`/manuais`) | Entregue, com atualização pelo navegador e edições antigas |
| Publicações avulsas | Entregue |
| Gestão de slots e itens com auditoria | Entregue |
| Tela para TV e tablet, WhatsApp, scanner de QR Code | Não iniciados |

**Qualidade:** 1.468 testes (1.467 passam, 1 pulado) e mais 113 no Chrome, `ruff` limpo, 56 migrations em cadeia linear.

## 2. Próximas tarefas

0. **Duas oficinas (v1.7):** código pronto na branch `feature/oficinas-bet-bei`, à espera da sua validação. A situação está em [`ROADMAP_OFICINAS.md`](../backlog/oficinas/ROADMAP_OFICINAS.md) e o que depende de outras pessoas, em [`PENDENCIAS.md`](../backlog/oficinas/PENDENCIAS.md). Roteiros: [servidor](../backlog/oficinas/ROTEIRO_SERVIDOR.md) e [entrada da Elétrica](../backlog/oficinas/ROTEIRO_ELETRICA.md).
1. **Correções da leitura completa:** 113 de 118 resolvidas. Resta a etapa 13 (celular), e falta validar a 12 (hospedagem) em um servidor. Fora delas, há o RV-04 na [revisão dos achados](../backlog/revisao_dos_achados_2026-12-23.md), de baixa severidade. A situação está em [`NEXT_CORRECOES.md`](../backlog/correcoes/NEXT_CORRECOES.md) e o plano em [`ROADMAP_CORRECOES.md`](../backlog/correcoes/ROADMAP_CORRECOES.md).
2. **Contratar a hospedagem** e seguir o [`ROTEIRO_SERVIDOR.md`](../backlog/oficinas/ROTEIRO_SERVIDOR.md). As correções entraram na `main` em 24/12/2026. A publicação automática está desligada até lá ([`merge_main.md`](merge_main.md)).
3. **API de consulta e conector para o Claude**, prevista para a v2.0: [plano](../backlog/Melhorias%20Futuras/api_consulta_claude.md).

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
