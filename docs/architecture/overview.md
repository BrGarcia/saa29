# Visão Geral da Arquitetura — SAA29

> **Sincronizado com o código em 24/12/2026** (versão 1.5.0, branch `development`).
> Fontes: `app/bootstrap`, `app/modules`, `app/shared` e `app/web`.

## 1. Estilo arquitetural

O SAA29 é um **monólito modular em camadas**:

```text
Navegador -> Router FastAPI -> Service -> ORM SQLAlchemy -> SQLite
```

| Camada | Onde fica | Responsabilidade |
|---|---|---|
| Páginas | `app/web/pages/` | Valida a sessão e entrega o HTML (Jinja2) |
| API | `app/modules/*/router.py` | Valida entrada e permissão, chama o service |
| Regras | `app/modules/*/service.py` | Regras de negócio e acesso ao ORM |
| Entidades | `app/modules/*/models.py` | Tabelas e relações |
| Contratos | `app/modules/*/schemas.py` | Entrada e saída em Pydantic v2 |

Não existe camada `repositories/`: o service usa a sessão do SQLAlchemy diretamente. Por exceção, `auth`, `panes` e `equipamentos` ainda têm consultas pontuais no router.

**Transação:** a dependência `get_db` faz commit ao fim da requisição e rollback em caso de erro. Alguns services também fazem commit próprio.

## 2. Estrutura do projeto

```text
app/
├── bootstrap/          # Montagem da aplicação
│   ├── main.py         # create_app, middlewares e routers
│   ├── events.py       # Início e encerramento da aplicação
│   ├── config/         # Configurações (Pydantic Settings) e parâmetros de imagem
│   ├── database.py     # Engine assíncrona, PRAGMAs e eventos
│   ├── dependencies.py # Sessão, autenticação e perfis
│   ├── seed.py         # Frota padrão, usada por scripts/db/init_db.py
│   └── tasks.py        # Backup no R2 e limpezas
├── modules/            # Domínios (seção 3)
├── shared/
│   ├── core/           # Enums, exceções, storage, validação de arquivos, fuso, textos e limites
│   ├── middleware/     # Cabeçalhos de segurança (CSP) e CSRF
│   ├── services/image/ # Conversão, redução e compressão de fotos
│   └── exporter.py     # Planilhas CSV e XLSX
└── web/
    ├── pages/          # Rotas HTML do desktop e do mobile (/m/)
    ├── templates/      # Jinja2
    └── static/         # CSS, JS, PDF.js e Service Worker
config/manuais/         # Categorias e aviso de impressão dos manuais
migrations/             # Alembic: 56 revisões, head a7c2e5b8d914
scripts/                # Banco, carga inicial, manutenção, manuais e PDFs
tests/                  # Unidade, integração, segurança, arquitetura e manuais
var/                    # Uploads, acervo e índice dos manuais (fora do Git)
```

## 3. Módulos

| Módulo | Prefixo | Responsabilidade |
|---|---|---|
| `auth` | `/auth` | Usuários, JWT, renovação e bloqueio de conta |
| `aeronaves` | `/aeronaves` | Cadastro e status da frota |
| `panes` | `/panes` | Ciclo das panes, anexos e responsáveis |
| `equipamentos` | `/equipamentos` | PNs, slots, itens, instalações, importação XLSX e auditoria |
| `vencimentos` | `/vencimentos` | Controles periódicos, execuções e prorrogações |
| `inspecoes` | `/inspecoes` | Tipos, catálogo de tarefas, execução e PDFs |
| `calendario` | `/api/v1/calendario` | Eventos do efetivo, datas previstas de entrega (DPE) e vencimentos |
| `dashboard` | `/dashboard` | Resumo da frota. Só leitura, sem tabelas |
| `publicacoes` | `/publicacoes` | Publicações avulsas: BO, BS, NPO e BT, com anexos e aplicabilidade |
| `manuais` | `/manuais` | Catálogo, leitura, links entre PDFs, lado a lado, busca, códigos de falha do FIM, favoritos e anotações por militar, e atualização do acervo |
| `pedidos` | `/pedidos` | Pedidos de material |
| `encarregado` | `/api/v1/encarregado` | Ciência das alterações feitas nos demais módulos |

As tabelas de cada domínio estão em [`Database.md`](Database.md) e as rotas em [`referencia-api.md`](referencia-api.md).

### Dependências entre módulos

- `dashboard` e `encarregado` leem os modelos dos outros domínios. `calendario` lê inspeções e vencimentos.
- `panes` e `inspecoes` atualizam o status da aeronave por `sincronizar_status_aeronave`.
- `equipamentos` chama `vencimentos` para que um item novo herde os controles do seu PN.
- `aeronaves`, `inspecoes` e `panes` formam um ciclo, contido por imports dentro de funções. Mover um deles para o topo do arquivo quebra a inicialização.
- `pedidos` é independente do catálogo de equipamentos, por decisão de projeto. A oficina do P/N chega pelo contrato `OficinaDoPnLookup` (`app/shared/contracts.py`), ligado em `bootstrap/dependencies.py`.

## 4. Inicialização e tarefas de fundo

`app/bootstrap/main.py` importa todos os modelos, registra middlewares e routers e publica `/static`. `events.py` cuida do início e do encerramento. Rodam ao iniciar ou em segundo plano:

- limpeza de tokens expirados, a cada hora;
- anexos presos há mais de 30 minutos no tratamento de imagem passam a `ERRO`, a cada 15 minutos;
- recuperação de uma atualização dos manuais interrompida, só na partida;
- backup do banco no Cloudflare R2, com `STORAGE_BACKEND=r2`, até 2 minutos depois de uma gravação e no encerramento. O disco é o que vale: a partida só restaura se não houver banco.

A leitura e a troca dos manuais rodam em processo separado (`scripts/manuais/operar.py`), com trava do sistema operacional (`app/shared/core/trava.py`). As limpezas periódicas usam a mesma trava para rodar em um processo só.

Use **um único processo**: com mais de um, as limpezas e o backup se repetem em cada um (LC-19).

Seeds não rodam na inicialização: a carga é manual, por `scripts/db/init_db.py` e `scripts/seed/seed.py`.

## 5. Requisição

1. **Página:** o router confere a sessão e renderiza a casca do HTML. Sem sessão, redireciona para `/login`.
2. **Dados:** o JavaScript da página chama a API com `apiFetch`, que envia o cookie e o token CSRF e renova a sessão quando ela expira.
3. **Permissão:** a dependência da rota valida o JWT, a blacklist, a conta ativa e o perfil. Ver [`RBAC.md`](RBAC.md).
4. **Tela:** o conteúdo vindo da API passa por `escapeHtml` antes de entrar no DOM.

Middlewares, na ordem em que a requisição passa: cabeçalhos de segurança (CSP), CORS, host confiável (quando `ALLOWED_HOSTS` não é `*`) e CSRF. Por ser o primeiro, a CSP vai também nas respostas de erro.

## 6. Frontend e CSP

Não há framework nem etapa de build. **Scripts inline são proibidos**: todo comportamento fica em arquivo `.js` próprio e os dados chegam por `data-*` ou pela API. O anexo em PDF é desenhado em `<canvas>` com o PDF.js local. Os manuais usam o visualizador oficial do PDF.js, em moldura do próprio SAA29. A regra completa está em [`CSP.md`](../methodology/CSP.md).

O mobile (`/m/`) tem templates e scripts próprios e pode ser instalado como aplicativo. Gravar sem rede está fora do escopo.

## 7. Relações principais

```mermaid
erDiagram
    USUARIOS ||--o{ PANES : "cria / conclui"
    USUARIOS ||--o{ PANE_RESPONSAVEIS : "assume"
    AERONAVES ||--o{ PANES : "recebe"
    SISTEMAS_ATA ||--o{ PANES : "classifica"
    PANES ||--o{ ANEXOS : "tem"
    PANES ||--o{ PANE_RESPONSAVEIS : "tem"

    MODELOS_EQUIPAMENTO ||--o{ SLOTS_INVENTARIO : "define"
    MODELOS_EQUIPAMENTO ||--o{ ITENS_EQUIPAMENTO : "origina"
    MODELOS_EQUIPAMENTO ||--o{ EQUIPAMENTO_CONTROLES : "exige"
    TIPOS_CONTROLE ||--o{ EQUIPAMENTO_CONTROLES : "compõe"
    ITENS_EQUIPAMENTO ||--o{ INSTALACOES : "entra em"
    SLOTS_INVENTARIO ||--o{ INSTALACOES : "localiza"
    AERONAVES ||--o{ INSTALACOES : "recebe"
    ITENS_EQUIPAMENTO ||--o{ CONTROLE_VENCIMENTOS : "possui"
    CONTROLE_VENCIMENTOS ||--o{ EXECUCOES_VENCIMENTO_HISTORICO : "registra"
    CONTROLE_VENCIMENTOS ||--o{ PRORROGACOES_VENCIMENTO : "estende"

    AERONAVES ||--o{ INSPECOES : "sofre"
    INSPECOES ||--o{ INSPECAO_EVENTO_TIPOS : "aplica"
    TIPOS_INSPECAO ||--o{ INSPECAO_EVENTO_TIPOS : "compõe"
    TIPOS_INSPECAO ||--o{ TAREFAS_TEMPLATE : "contém"
    TAREFAS_CATALOGO ||--o{ TAREFAS_TEMPLATE : "origina"
    INSPECOES ||--o{ INSPECAO_TAREFAS : "executa"

    PUBLICACOES_AVULSAS ||--o{ PUBLICACAO_AVULSA_ANEXOS : "tem"
    PUBLICACOES_AVULSAS ||--o{ PUBLICACAO_AVULSA_AERONAVES : "aplica-se a"
    USUARIOS ||--o{ MANUAIS_FAVORITOS : "guarda"
    USUARIOS ||--o{ MANUAIS_LEITURAS : "guarda"
    USUARIOS ||--o{ MANUAIS_ANOTACOES : "guarda"
    AERONAVES ||--o{ PEDIDOS : "recebe"
    USUARIOS ||--o{ CALENDAR_EVENTS : "tem"
    USUARIOS ||--o{ ENCARREGADO_CIENCIAS : "registra"
```

## 8. Decisões de arquitetura

| Registro | Decisão |
|---|---|
| [ADR-001](./adr/001-stack-tecnologica.md) | Tecnologias principais e persistência |
| [ADR-002](./adr/002-autenticacao-jwt.md) | JWT com renovação e blacklist |
| [ADR-003](./adr/003-heranca-controles-vencimento.md) | Herança de controles no service |
| [ADR-004](./adr/004-modulo-publicacoes.md) | Publicações: substituído pelo ADR-006 |
| [ADR-005](./adr/005-fuso-horario.md) | Fuso único: grava em UTC, decide e exibe em `APP_TIMEZONE` |
| [ADR-006](./adr/006-modulo-manuais.md) | Manuais: motor do `manuais-a29`, sem PyMuPDF |

O banco é **SQLite por decisão definitiva** (RN-14). Trechos de documentos antigos que citam PostgreSQL perderam a validade.

## 9. Características gerais

| Tema | Como é tratado |
|---|---|
| Desempenho | Acesso assíncrono, SQLite em modo WAL, consultas agregadas |
| Segurança | CSP estrita, CSRF, cookies HttpOnly, JWT de 15 min, limites de requisição, validação do conteúdo dos arquivos |
| Rastreabilidade | Exclusão lógica, auditoria de dados mestres, histórico de execuções, ciência do encarregado |
| Arquivos | Disco local ou Cloudflare R2, pela mesma interface (`StorageService`) |
| Testes | 1.468 testes e mais 113 no Chrome; banco em memória, com chaves estrangeiras ligadas e cada teste desfeito por inteiro |

## 10. Ambiente atual

Desde dezembro de 2026 a VPS e a hospedagem estão inativas: o sistema roda apenas em `localhost`. O código está pronto para um servidor novo (LC-05, LC-17, LC-18 e LC-19); os passos estão em [`ROTEIRO_SERVIDOR.md`](../backlog/oficinas/ROTEIRO_SERVIDOR.md).
