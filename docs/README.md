# 📚 Documentação Oficial — SAA29

> **Sistema de Gestão de Panes, Aeronaves e Inventário A-29 (FAB)**  
> *Versão do projeto: 1.5.0 · Documentação revisada em 24/12/2026*

[![Python](https://img.shields.io/badge/Python-3.12-blue)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green)](https://fastapi.tiangolo.com)
[![SQLite](https://img.shields.io/badge/SQLite-3-blue)](https://sqlite.org)
[![Uso Interno](https://img.shields.io/badge/Uso-Interno%20FAB-yellow)]()

---

## 🗺️ Mapa de Navegação da Documentação

A documentação do SAA29 é organizada em camadas para facilitar a consulta por desenvolvedores e modelos de IA:

```text
docs/
├── README.md                 # 📍 [VOCÊ ESTÁ AQUI] Índice da documentação
├── ROADMAP.md                # 🗺️ Versões e planejamento
├── plano_oficinas_bet_bei.md # Decisões das duas oficinas (ELT e ELE)
├── modelos_carga/            # Planilhas modelo para a entrada da Elétrica (fora do Git)
├── MIGRACAO_NODEJS_ESPECIFICACAO.md # Proposta descartada em 12/2026
├── relatorio_seguranca.md    # Auditoria de segurança de 08/2026
│
├── architecture/             # 🏗️ Arquitetura
│   ├── overview.md           # Visão geral e módulos
│   ├── Database.md           # Tabelas e colunas, extraídas do código
│   ├── referencia-api.md     # Rotas e permissões, extraídas do código
│   ├── RBAC.md               # Permissões por perfil
│   └── adr/                  # Decisões de arquitetura
│
├── backlog/                  # 📋 Trabalho aberto
│   ├── achados_leitura_completa_2026-12.md  # ⚠️ Defeitos conhecidos (LC-01 a LC-118; restam 9)
│   ├── revisao_dos_achados_2026-12-23.md    # Conferência das correções e pontos novos (RV)
│   ├── oficinas/             # 🔧 Duas oficinas: roadmap por módulo e pendências
│   ├── correcoes/            # Plano e situação das correções, por etapa
│   ├── modulo_publicacoes/   # Manuais e publicações: plano da troca (14) e histórico do módulo antigo
│   ├── modulo_display/       # Tela para TV e tablet (proposta)
│   ├── modulo_whatsapp/      # Avisos por WhatsApp (estudo)
│   ├── modulo_mobile/        # Pendências do mobile
│   ├── ssl_https_vps/        # HTTPS na VPS (suspenso)
│   ├── revisor/              # Revisões por módulo
│   ├── Melhorias Futuras/    # Outras propostas
│   └── resolvidos/           # Histórico do que foi concluído
│
├── core/                     # 📚 Requisitos (SRS.md) e especificação (SPECS.md)
├── guides/                   # 🛠️ Desenvolvimento, testes, segurança e R2
├── ia/                       # 🧠 Contexto compacto para modelos de IA
├── legacy/                   # 📦 Histórico, sem vigência
├── manual/                   # 📖 Manual do usuário e guia de HTTPS
├── methodology/              # 📈 NEXT.md, estado atual, changelog, CSP.md e merge_main.md
├── summaries/                # 📝 Resumos
└── tdd/                      # 🧪 Testes por módulo
```

---

## 🚀 Início Rápido

```bash
git clone <repo>
cd SAA29
python -m venv .venv

# Windows
.venv\Scripts\activate

pip install -r requirements-dev.txt
copy .env.example .env

python -m alembic upgrade head
python scripts/db/init_db.py
python scripts/run_app.py
```

O sistema abre em `http://localhost:8000`. As rotas estão em [`architecture/referencia-api.md`](architecture/referencia-api.md).

> ⚠️ Se já existe um `saa29_local.db` com dados, copie o arquivo antes de migrar.

---

## 🛠️ Stack Tecnológica

| Camada | Tecnologia |
|--------|-----------|
| Backend | FastAPI |
| ORM | SQLAlchemy 2.x async |
| Banco | SQLite + aiosqlite (decisão definitiva, RN-14) |
| Migrações | Alembic |
| Validação | Pydantic v2 |
| Auth | JWT (HS256) + refresh token + blacklist |
| Frontend | Jinja2 + Vanilla JS + CSS |
| Segurança | CSRF, CSP estrita, permissão por perfil em cada rota, limite de requisições |
| Upload/Storage | Local ou Cloudflare R2 |
| PDF | ReportLab (emissão); pikepdf, pypdfium2 e pdfplumber (leitura dos manuais); PDF.js (visualização) |

---

## 📌 Documentos Essenciais por Perfil

- **Para retomar o projeto:** [Situação e próximos passos](methodology/NEXT.md) | [Defeitos conhecidos](backlog/achados_leitura_completa_2026-12.md)
- **Leitura obrigatória antes de mexer na interface:** [CSP](methodology/CSP.md)
- **Para Desenvolvedores:** [Guia de Desenvolvimento](guides/guia-desenvolvimento.md) | [Guia de Testes](guides/guia-testes.md) | [Especificações Técnicas](core/SPECS.md)
- **Para Arquitetos:** [Visão Geral de Arquitetura](architecture/overview.md) | [Modelagem de Banco](architecture/Database.md) | [Referência da API](architecture/referencia-api.md)
- **Para Operação / Hangar:** [Manual do Sistema](manual/manual_sistema.md) | [ROADMAP](ROADMAP.md) | [Estado Atual e Futuro](methodology/ESTADO_ATUAL_E_FUTURO.MD)
