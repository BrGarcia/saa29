# NEXT.md — Situação e próximos passos

> **Atualizado em:** 22/12/2026 · **Versão:** 1.5.0 · **Branch de trabalho:** `development`
> **Ambiente:** VPS e hospedagem inativas. O trabalho segue apenas em `localhost`.

## 1. Situação

| Frente | Situação |
|---|---|
| Panes, aeronaves, efetivo, vencimentos, inspeções, calendário e dashboard | Entregues |
| PDFs da Ordem de Inspeção e do checklist | Entregues |
| Importação de inventário por planilha | Entregue, com defeito grave (LC-04) |
| Conferência do inventário com o SILOMS | Entregue na `development`; falta testar com planilha real |
| Mobile (`/m/`) | Entregue, sem teste em aparelho físico |
| Pedidos | Entregue |
| Ciência do encarregado | Entregue |
| Publicações e FIM | Entregue. A publicação pela tela tem defeito grave (LC-01) |
| Gestão de slots e itens com auditoria | Entregue |
| Tela para TV e tablet, WhatsApp, scanner de QR Code | Não iniciados |

**Qualidade:** 838 testes (835 passam, 3 pulados), `ruff` limpo, 42 migrations em cadeia linear. A leitura completa do código, em dezembro de 2026, encontrou defeitos que a suíte não pega.

## 2. Próximas tarefas

Os códigos LC estão em [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md).

1. **Trocar as credenciais expostas** em documentos e no histórico do Git (LC-106, LC-08).
2. **Corrigir o que hoje dá resultado errado ou perde dado:**
   - LC-01: publicar edição pela tela apaga os PDFs;
   - LC-02: dashboard e PDFs mostram item vencido como em dia;
   - LC-03: cadastro de aeronave pela tela sempre falha;
   - LC-04: importação de planilha grava números de série inventados.
3. **Neutralizar scripts perigosos:** LC-07 e LC-99.
4. **Decidir as regras em aberto:** permissões (LC-108) e regras de vencimento (seção 8 dos achados).
5. **Fechar as pendências de CSP** (LC-09 a LC-11), sem afrouxar a política.
6. **Fazer o merge na `main`** (faltam a conferência com o SILOMS, a retomada do envio de edições, a correção do botão Cancelar e a documentação), seguindo [`merge_main.md`](merge_main.md).

**Decisão estratégica pendente:** a hospedagem. A [especificação de migração para Node.js](../MIGRACAO_NODEJS_ESPECIFICACAO.md) propõe trocar a VPS por hospedagem compartilhada. Não há registro de aprovação nem código iniciado. Se a opção for continuar em Python, resolva LC-05, LC-06 e LC-17 a LC-19 antes de contratar.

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
