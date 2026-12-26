# ROADMAP.md – Roteiro de Entregas e Evolução SAA29

**Projeto:** SAA29 – Sistema de Gestão de Panes – Manutenção A-29

---

## 📊 Visão Geral do Ciclo de Vida

```
v1.x: Estabilização e UX   ██ Concluído (v1.5.0)
v1.6: Correções            ▓░ Etapas 0 a 11 concluídas; 12 e 13 adiadas
v1.7: Duas oficinas        ▓░ Código pronto (ELT e ELE)
v2.0: Pedidos e Hangar     ▓░ Parcial (pedidos e mobile entregues)
v3.0: Inteligência e Dados ░░ Planejado (Analytics)
v4.0: Conformidade Legal   ░░ Planejado (Oficialização)
v5.0: Ecossistema Total    ░░ Visão Final (IA & Supply)
```

---

## 🚀 Etapa atual: v1.6 — Correções da leitura completa

*Atualizado em 24/12/2026. O ciclo de refatoração FABLE 5, que ocupava esta seção, foi concluído em agosto de 2026.*

Correção dos achados LC-01 a LC-118, **por módulo e uma etapa por vez**. As etapas 0 a 11 estão na `main` desde 24/12/2026, com 109 achados resolvidos. Restam a 12 (hospedagem, quando houver servidor) e a 13 (celular). A etapa 10 trocou o módulo de manuais pelo do `manuais-a29`.

- **Plano e etapas:** [`backlog/correcoes/ROADMAP_CORRECOES.md`](backlog/correcoes/ROADMAP_CORRECOES.md)
- **Situação e próximo passo:** [`backlog/correcoes/NEXT_CORRECOES.md`](backlog/correcoes/NEXT_CORRECOES.md)
- **Descrição dos defeitos:** [`backlog/achados_leitura_completa_2026-12.md`](backlog/achados_leitura_completa_2026-12.md)

**Decisão de 22/12/2026:** o sistema continua em **Python**. A [migração para Node.js](MIGRACAO_NODEJS_ESPECIFICACAO.md) não será feita. A VPS segue inativa, e os achados de hospedagem são a etapa 12 do plano.

---

## 🔧 v1.7 — Duas oficinas (ELT e ELE)

O sistema passa a atender a Eletrônica (ELT) e a Elétrica (ELE) com a mesma frota e o mesmo login. Vai ao servidor só com a Eletrônica e recebe a Elétrica depois do período de testes.

- **Etapas, por módulo:** [`backlog/oficinas/ROADMAP_OFICINAS.md`](backlog/oficinas/ROADMAP_OFICINAS.md)
- **Pendências e problemas:** [`backlog/oficinas/PENDENCIAS.md`](backlog/oficinas/PENDENCIAS.md)
- **Decisões do responsável:** [`plano_oficinas_bet_bei.md`](plano_oficinas_bet_bei.md) e [ADR-007](architecture/adr/007-oficinas.md)

---

## ✅ Histórico de Versões Concluídas (v1.x)

- [x] **v1.0.0**: Lançamento estável com CRUD de Panes, Frota e Efetivo.
- [x] **v1.1.0**: Implementação de Soft Delete de usuários e Interface de Intervenção Direta.
- [x] **v1.2.0**: Exportação universal de relatórios (CSV/XLSX), desacoplamento de contratos DDD (`AeronaveLookupProtocol`), matriz CI/CD no GitHub Actions e 179 testes automatizados com 100% de sucesso.
- [x] **v1.3.0**: Emissão de PDF da Ordem de Inspeção e Checklist de Manutenção (`/inspecoes/{id}/pdf` e `/inspecoes/{id}/checklist` no formato A4 oficial FAB).
- [x] **v1.4.0**: Módulo Mobile da Linha de Voo (`/m/`), menu hambúrguer off-canvas drawer, baixa de tarefas em 1 toque, sincronização automatizada e atômica da hierarquia de status de aeronaves (DISPONÍVEL ➔ INDISPONÍVEL), conformidade estrita com CSP e 205 testes automatizados com 100% de sucesso.
- [x] **v1.5.0 (Atual)**: módulos Publicações, Pedidos e Encarregado, mobile instalável, histórico de execuções de vencimento, gestão de slots e itens com auditoria e revisão FABLE 5 de todos os módulos.

---

## 📦 v2.0 – Central de Pedidos e Mobilidade Hangar

*Objetivo: Levar a gestão de reposição e operações de campo para debaixo da asa da aeronave.*

- [x] **Central de Pedidos (backend)**: entidade independente do catálogo de equipamentos, número informado pelo usuário e único, permissões para Encarregado, Inspetor e Administrador.
- [x] **Central de Pedidos (interface)**: página `/pedidos` com resumo, filtros, criação, atendimento e cancelamento. Histórico em `backlog/resolvidos/modulo_pedidos/`.
- [x] **Mobile instalável (PWA)**: frota, página da aeronave com quatro abas e atalho para os manuais. Gravar sem rede está fora do escopo. Falta testar em aparelho físico.
- [ ] **API de consulta e conector para o Claude**: perguntar pela frota, panes, vencimentos e manuais no computador ou no celular, sem entrar no site. Somente leitura, com chave vinculada ao login. O uso no celular depende da VPS (etapa 12 das correções). Plano em [`backlog/Melhorias Futuras/api_consulta_claude.md`](backlog/Melhorias%20Futuras/api_consulta_claude.md).
- [ ] **Subsistema da pane**: segundo filtro, opcional, depois do sistema ATA, para encurtar a lista de procedimentos do FIM. Especificado em [`backlog/subsistema_da_pane.md`](backlog/subsistema_da_pane.md).
- [ ] **Tela para TV e tablet**: especificada em `backlog/modulo_display/`.
- [ ] **Scanner de QR Code**: Identificação instantânea de aeronaves e caixas pretas via câmera do dispositivo.
- [ ] **Gestão de Evidências Pro**: Upload múltiplo de fotos com ferramentas de anotação (desenhar círculos em falhas físicas) diretamente na imagem.

---

## 🧠 v3.0 – Inteligência e Performance (The Analytical Version)

*Objetivo: Transformar registros em dados estratégicos para o Comando.*

- **Dashboard de MTTR / MTBF**: Cálculos automáticos de Tempo Médio de Reparo e Tempo Médio Entre Falhas por sistema (ATA).
- **Análise de Tendências**: Identificação automática de "aeronaves problemáticas" ou sistemas com falhas recorrentes acima da média.
- **Gestão de Estoque Local**: Vínculo básico de peças (P/N e S/N) utilizadas na pane, com alerta de nível crítico de componentes em prateleira.
- **Central de Alertas**: Notificações via Telegram/E-mail para Encarregados quando uma pane crítica for aberta ou ultrapassar 24h sem solução.

---

## 📝 v4.0 – Conformidade e Formalismo (The Formal Version)

*Objetivo: Eliminar o papel e oficializar o sistema como fonte única de verdade.*

- **Gerador de Documentos Oficiais**: Exportação automática de Folhas de Alteração e registros de caderneta no padrão oficial da FAB em PDF.
- **Assinatura Digital (ICP-Brasil)**: Integração com certificados digitais (Token/Nuvem) para assinatura eletrônica de ordens de serviço.
- **Advanced TBO Tracking**: Controle rigoroso de vida útil de componentes por horas de voo e ciclos, com cronômetro visual de vencimento.

---

## 🌐 v5.0 – Ecossistema e Autonomia (The Enterprise Version)

*Objetivo: Manutenção preditiva e integração total da cadeia logística.*

- **IA Preditiva**: Algoritmo que prevê a probabilidade de falha de um componente baseando-se no histórico de telemetria e voo.
- **Pedigree Total do Componente**: Histórico completo de cada S/N, rastreando por quais aeronaves passou e quais intervenções sofreu desde a incorporação.
- **Supply Chain Integration**: Comunicação automática com sistemas logísticos superiores para solicitação de compra/suprimento ao atingir estoque mínimo.

---

## 🏁 Critérios de Sucesso da Evolução

| Versão | Meta Principal |
|--------|----------------|
| **v1.6** | Nenhum achado de severidade alta em aberto. |
| **v2.0** | Gestão de pedidos integrada ao inventário e redução do tempo de digitação no hangar em 50%. |
| **v3.0** | Identificação de 100% das falhas repetitivas via sistema. |
| **v4.0** | Redução de 90% no uso de papel para registros técnicos. |
| **v5.0** | Aumento da disponibilidade média da frota em 15% via predição. |

---

*Uso interno – Força Aérea Brasileira.*
