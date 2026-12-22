# ROADMAP.md – Roteiro de Entregas e Evolução SAA29

**Projeto:** SAA29 – Sistema de Gestão de Panes – Eletrônica A-29

---

## 📊 Visão Geral do Ciclo de Vida

```
v1.x: Estabilização e UX   ██ Concluído (v1.5.0)
v1.6: Correções            ░░ Próxima entrega
v2.0: Pedidos e Hangar     ▓░ Parcial (pedidos e mobile entregues)
v3.0: Inteligência e Dados ░░ Planejado (Analytics)
v4.0: Conformidade Legal   ░░ Planejado (Oficialização)
v5.0: Ecossistema Total    ░░ Visão Final (IA & Supply)
```

---

## 🚀 Próxima etapa: v1.6 — Correções da leitura completa

*Atualizado em 22/12/2026. O ciclo de refatoração FABLE 5, que ocupava esta seção, foi concluído em agosto de 2026.*

Os defeitos estão em [`backlog/achados_leitura_completa_2026-12.md`](backlog/achados_leitura_completa_2026-12.md):

- [ ] **1. Segurança do repositório:** trocar credenciais expostas e retirar o backup de banco versionado (LC-106, LC-08).
- [ ] **2. Defeitos graves de uso:** publicação pela tela, status de vencimento, cadastro de aeronave e importação de planilha (LC-01 a LC-04).
- [ ] **3. Scripts perigosos:** LC-07 e LC-99.
- [ ] **4. Decisões de regra:** permissões por perfil (LC-108) e vencimentos (seção 8 dos achados).
- [ ] **5. CSP:** LC-09, LC-10 e LC-11, sem afrouxar a política.
- [ ] **6. Rastreabilidade:** LC-43, LC-44, LC-64 e LC-72.
- [ ] **7. Integração:** levar a `development` para a `main`, conforme `methodology/merge_main.md`.

### Decisão estratégica pendente: hospedagem

A VPS está inativa. Há dois caminhos:

| Caminho | O que exige |
|---|---|
| Continuar em Python, com nova VPS | Resolver antes LC-05, LC-06, LC-17, LC-18 e LC-19 |
| Migrar para Node.js em hospedagem compartilhada | Aprovar a [especificação](MIGRACAO_NODEJS_ESPECIFICACAO.md) e validar a hospedagem com o teste da Fase 0 |

A escolha afeta quanto vale investir nas correções que só aparecem em produção.

---

## ✅ Histórico de Versões Concluídas (v1.x)

- [x] **v1.0.0**: Lançamento estável com CRUD de Panes, Frota e Efetivo.
- [x] **v1.1.0**: Implementação de Soft Delete de usuários e Interface de Intervenção Direta.
- [x] **v1.2.0**: Exportação universal de relatórios (CSV/XLSX), desacoplamento de contratos DDD (`AeronaveLookupProtocol`), matriz CI/CD no GitHub Actions e 179 testes automatizados com 100% de sucesso.
- [x] **v1.3.0**: Emissão de PDF da Ordem de Inspeção e Checklist de Manutenção (`/inspecoes/{id}/pdf` e `/inspecoes/{id}/checklist` no formato A4 oficial FAB).
- [x] **v1.4.0**: Módulo Mobile da Linha de Voo (`/m/`), menu hambúrguer off-canvas drawer, baixa de tarefas em 1 toque, sincronização automatizada e atômica da hierarquia de status de aeronaves (DISPONÍVEL ➔ INDISPONÍVEL), conformidade estrita com CSP e 205 testes automatizados com 100% de sucesso.
- [x] **v1.5.0 (Atual)**: módulos Publicações, Pedidos e Encarregado, mobile instalável, histórico de execuções de vencimento e revisão FABLE 5 de todos os módulos. Na `development`, ainda fora da `main`: gestão de slots e itens com auditoria e retomada do envio de edições.

---

## 📦 v2.0 – Central de Pedidos e Mobilidade Hangar

*Objetivo: Levar a gestão de reposição e operações de campo para debaixo da asa da aeronave.*

- [x] **Central de Pedidos (backend)**: entidade independente do catálogo de equipamentos, número informado pelo usuário e único, permissões para Encarregado, Inspetor e Administrador.
- [x] **Central de Pedidos (interface)**: página `/pedidos` com resumo, filtros, criação, atendimento e cancelamento. Histórico em `backlog/resolvidos/modulo_pedidos/`.
- [x] **Mobile instalável (PWA)**: frota, página da aeronave com quatro abas e publicações. Gravar sem rede está fora do escopo. Falta testar em aparelho físico.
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
