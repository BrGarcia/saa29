# SAA29 — Estado Atual do Projeto e Roadmap Futuro

Bem-vindo ao guia do **SAA29 (Sistema de Gestão de Panes – Eletrônica A-29)**. Este documento foi escrito em linguagem natural e descomplicada para que, se você precisar mexer no projeto no futuro, compreenda imediatamente a proposta, como ele funciona e por onde começar.

---

## 1. O que é o SAA29? (A Ideia Geral)

O SAA29 é um sistema web desenvolvido para gerenciar e acompanhar a manutenção dos sistemas eletrônicos (aviônicos) da frota de aeronaves **A-29 Super Tucano**. 

Em termos práticos, ele funciona como uma "torre de controle" para os mecânicos e gestores de hangar. Em vez de usar planilhas soltas ou papéis para anotar quando um rádio quebrou ou quando um painel precisa de calibração, tudo é registrado de forma centralizada e transparente no SAA29. 

O sistema garante que:
*   Os mecânicos saibam exatamente quais falhas resolver.
*   Os inspetores validem a segurança do trabalho antes da aeronave voar.
*   Os chefes de manutenção (encarregados) vejam na tela a disponibilidade de toda a frota em tempo real.
*   Nenhum componente voe com prazo de calibração ou manutenção vencido.

---

## 2. O que o sistema já faz hoje? (versão 1.5.0, dezembro de 2026)

1.  **Dashboard:** resumo da frota, panes críticas, vencimentos, inspeções ativas e calendário da semana.
2.  **Panes:** registro de falhas com fotos e documentos, responsáveis, sistema ATA e histórico. Abrir uma pane deixa a aeronave `INDISPONIVEL`, mas ela pode ser liberada à mão. Ao concluir a última, ela volta a `DISPONIVEL`, desde que não haja inspeção ativa.
3.  **Inspeções:** revisões periódicas com checklist, tarefas avulsas, data prevista de entrega e emissão em PDF da Ordem de Inspeção e do checklist.
4.  **Inventário:** qual equipamento, com número de série, está em cada posição de cada aeronave. Inclui importação por planilha, conferência com a planilha do SILOMS e cadastro de posições e itens com trilha de auditoria.
5.  **Vencimentos:** prazos de calibração e teste por equipamento, com alerta 30 dias antes (7 na prorrogação), prorrogação justificada, histórico de execuções e exibição no Calendário.
6.  **Calendário e efetivo:** férias, dispensas e serviços da equipe, com proteção de eventos particulares, junto com as entregas previstas das inspeções e os vencimentos. Quem está indisponível hoje aparece no Efetivo e no Dashboard.
7.  **Manuais e publicações:** consulta aos manuais técnicos, com links entre eles, busca no conteúdo e por código de falha, lado a lado, favoritos e anotações por militar, e atualização pelo navegador, a partir do DVD. A edição antiga continua disponível para consulta. Os boletins avulsos (BO, BS, NPO, BT) têm cadastro próprio.
8.  **Pedidos:** acompanhamento de pedidos de material, normais e de emergência. O número é o emitido pelo sistema da FAB, digitado pelo usuário.
9.  **Encarregado:** lista das alterações recentes em panes, inspeções, inventário e vencimentos, para o encarregado dar ciência.
10. **Mobile (`/m/`):** interface para a linha de voo, instalável no celular. Exige conexão para gravar.
11. **Relatórios:** exportação em CSV e Excel de panes, inventário, inspeções e pedidos.
12. **Segurança:** quatro perfis de acesso (ver [`RBAC.md`](../architecture/RBAC.md)), bloqueio após falhas de login e CSP estrita, sem scripts inline.
13. **Backup no Cloudflare R2:** opcional, só com o armazenamento R2 configurado. A restauração automática na partida precisa de correção antes de voltar a ser usada (LC-05).

### O que precisa de atenção

A leitura completa do código, em dezembro de 2026, encontrou 118 defeitos. 109 já foram corrigidos. Os nove restantes não afetam o uso no computador:

*   **hospedagem** (quatro): resolver antes de contratar um servidor;
*   **celular** (cinco): entre eles, instalar equipamento pelo celular ainda não funciona. Use o computador.

**Não inicie o sistema pelo Docker nem restaure o banco pelo R2** até a correção do LC-05: os dados locais podem ser trocados por uma cópia antiga.

A lista completa está em [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md).

---

## 3. Como o sistema se organiza por dentro?

```text
SAA29/
├── app/
│   ├── bootstrap/     # Configuração, banco, inicialização e tarefas de fundo
│   ├── modules/       # Regras de negócio, um diretório por assunto
│   │   ├── aeronaves/     auth/        calendario/   dashboard/
│   │   ├── encarregado/   equipamentos/ inspecoes/   panes/
│   │   └── manuais/       pedidos/     publicacoes/ vencimentos/
│   ├── shared/        # Segurança, arquivos, exportação e utilitários
│   └── web/           # Páginas, CSS e JavaScript (desktop e mobile)
├── config/            # Ajustes dos manuais
├── docs/              # Documentação
├── migrations/        # Histórico da estrutura do banco
├── scripts/           # Carga inicial, manutenção e manuais
├── tests/             # 1.274 testes automatizados, mais 78 no navegador
└── var/               # Acervo dos manuais e arquivos enviados (fora do Git)
```

---

## 4. Ideias para o futuro

1.  **Tela para TV e tablet do hangar:** especificada em `docs/backlog/modulo_display/`.
2.  **Avisos por WhatsApp:** estudo em `docs/backlog/modulo_whatsapp/`. Depende de decisão institucional sobre sigilo.
3.  **Leitura de QR Code** para localizar aeronaves e equipamentos.
4.  **Lista de afazeres do hangar:** `docs/backlog/Melhorias Futuras/implementacao_toDo_list.md`.
5.  **Botão "Exportar" nas telas:** `docs/backlog/Melhorias Futuras/botao_exportar.md`.
6.  **Cópia do banco pela tela de configurações:** `docs/backlog/feature_gestao_banco_dados.md`.
7.  **Perguntar ao Claude pela frota, panes e manuais**, sem entrar no site: [`api_consulta_claude.md`](../backlog/Melhorias%20Futuras/api_consulta_claude.md). Prevista para a v2.0.

O sistema continua em Python: a [migração para Node.js](../MIGRACAO_NODEJS_ESPECIFICACAO.md) foi descartada em 22/12/2026. O banco continua sendo SQLite: a troca por PostgreSQL foi descartada (RN-14).

---

### Dicas para quem retomar o projeto

*   Comece por [`NEXT.md`](NEXT.md).
*   Copie o banco antes de mudar a estrutura. Depois, gere e revise a migração:
    ```bash
    python -m alembic revision --autogenerate -m "descricao"
    python -m alembic upgrade head
    ```
*   Rode os testes antes de cada commit: `python -m pytest -q`.
*   Merge na `main` só com o backup manual do banco feito, conforme [`merge_main.md`](merge_main.md).
