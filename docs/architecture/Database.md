# Modelo de Banco de Dados — SAA29

> **Sincronizado com o código em 24/12/2026.** As tabelas abaixo foram extraídas dos modelos SQLAlchemy.
> **Revisão do Alembic (head):** `c5e8a1d7f324` · **41 tabelas de domínio** · 58 migrations em cadeia linear.

## 1. Regras gerais

- O banco é **SQLite**, por decisão definitiva (RN-14 em `docs/ia/rules.ctx`). Não há plano de migração para PostgreSQL.
- `app/bootstrap/database.py` liga `foreign_keys=ON`, `journal_mode=WAL`, `synchronous=NORMAL` e `busy_timeout=15000`.
- Chaves primárias são UUID gerados na aplicação e gravados como 32 dígitos hexadecimais, sem hífens. `token_blacklist` usa o próprio `jti`.
- `created_at` e `updated_at` são preenchidos automaticamente.
- `aeronaves.status` guarda o **nome** do enum (`INSPECAO`), embora a API mostre o valor (`INSPEÇÃO`).
- O índice dos manuais (`var/manuais/indice/catalog.db`) é um SQLite à parte, fora do Alembic. **Verificar acervo**, em `/manuais/atualizar`, o refaz.
- O banco local está em uso: faça uma cópia do arquivo antes de qualquer migração ou ajuste manual.

**Legenda:** PK = chave primária · FK→ = chave estrangeira, com a ação de exclusão entre parênteses · NN = obrigatório · `=x` = valor padrão.

## 2. Domínios

| Domínio | Módulo | Tabelas |
|---|---|---|
| Oficinas | `app/modules/oficinas` | `oficinas` |
| Autenticação | `app/modules/auth` | `usuarios`, `usuario_oficinas`, `usuario_consultas`, `token_blacklist`, `token_refresh` |
| Aeronaves | `app/modules/aeronaves` | `aeronaves` |
| Panes | `app/modules/panes` | `sistemas_ata`, `panes`, `pane_oficinas`, `pane_mudancas`, `anexos`, `pane_responsaveis` |
| Equipamentos | `app/modules/equipamentos` | `modelos_equipamento`, `slots_inventario`, `itens_equipamento`, `instalacoes`, `auditoria_dados_mestres` |
| Vencimentos | `app/modules/vencimentos` | `tipos_controle`, `equipamento_controles`, `controle_vencimentos`, `execucoes_vencimento_historico`, `prorrogacoes_vencimento` |
| Inspeções | `app/modules/inspecoes` | `tipos_inspecao`, `tarefas_catalogo`, `tarefas_template`, `inspecoes`, `inspecao_evento_tipos`, `inspecao_oficinas`, `inspecao_tarefas` |
| Calendário | `app/modules/calendario` | `event_types`, `calendar_events` |
| Pedidos | `app/modules/pedidos` | `pedidos` |
| Encarregado | `app/modules/encarregado` | `encarregado_ciencias` |
| Publicações avulsas | `app/modules/publicacoes` | `publicacoes_avulsas`, `publicacao_avulsa_anexos`, `publicacao_avulsa_aeronaves` |
| Manuais | `app/modules/manuais` | `manuais_favoritos`, `manuais_leituras`, `manuais_anotacoes` |
| Dashboard | `app/modules/dashboard` | Nenhuma: só lê os demais |

## 3. Autenticação

### 3.1 `usuarios`

Militares e credenciais. `funcao` guarda o perfil de acesso.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `nome` | String(150) | NN |
| `posto` | String(30) | NN |
| `especialidade` | String(50) | — |
| `funcao` | String(50) | NN |
| `ramal` | String(20) | — |
| `trigrama` | String(3) | — |
| `username` | String(50) | UNIQUE · NN |
| `senha_hash` | String(255) | NN |
| `ativo` | bool | NN · =True |
| `failed_login_attempts` | int | NN · =0 |
| `locked_until` | DateTime tz | — |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

### 3.1.1 `oficinas`

Oficinas que dividem a frota (ADR-007). A inativa não aparece para ninguém.

| Coluna | Tipo | Restrições |
|---|---|---|
| `sigla` | String(10) | PK |
| `nome` | String(60) | UNIQUE · NN |
| `ativa` | bool | NN · =False |
| `ordem` | int | NN · =0 |
| `created_at` | DateTime tz | NN |

### 3.1.2 `usuario_oficinas` e `usuario_consultas`

Onde o militar atua e quais janelas de outra oficina ele só consulta. Sem linha, não há acesso.

| Coluna | Tipo | Restrições |
|---|---|---|
| `usuario_id` | UUID | PK · FK→`usuarios` (CASCADE) |
| `oficina` | String(10) | PK · FK→`oficinas` (RESTRICT) |
| `janela` | String(20) | PK, só em `usuario_consultas`: `PANES`, `INSPECOES`, `INVENTARIO`, `VENCIMENTOS`, `PEDIDOS` ou `CIENCIA` |

### 3.2 `token_blacklist`

Access tokens revogados no logout.

| Coluna | Tipo | Restrições |
|---|---|---|
| `jti` | String(36) | PK |
| `expira_em` | DateTime tz | NN |
| `criado_em` | DateTime tz | NN |

### 3.3 `token_refresh`

Refresh tokens emitidos, para rotação e revogação.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `usuario_id` | UUID | FK→usuarios.id(CASCADE) · NN |
| `jti` | String(36) | UNIQUE · NN |
| `expira_em` | DateTime tz | NN |
| `criado_em` | DateTime tz | NN |
| `revogado_em` | DateTime tz | — |

## 4. Efetivo

Sem tabela própria. As indisponibilidades vêm dos eventos do Calendário (seção 10.2); a tabela `indisponibilidades` foi removida no LC-110.

## 5. Aeronaves

### 5.1 `aeronaves`

Células da frota.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `part_number` | String(50) | — |
| `serial_number` | String(50) | UNIQUE · NN |
| `matricula` | String(20) | UNIQUE · NN |
| `modelo` | String(50) | NN · =A-29 |
| `status` | Enum(20) | NN · =DISPONIVEL |
| `status_anterior_inativacao` | Enum(20) | — |
| `status_anterior_inspecao` | Enum(20) | — |
| `horas_voo_total` | Float | NN · =0.0 · último lançamento de `aeronave_horas` |
| `data_inicio_operacao` | Date | — |
| `horas_atualizadas_em` | DateTime tz | — |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

### 5.2 `aeronave_horas`

Lançamentos de horas de voo. Nenhum é alterado ou apagado.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `aeronave_id` | UUID | FK→aeronaves.id(RESTRICT) · NN · índice |
| `horas` | Float | NN · total acumulado no dia |
| `data` | Date | NN |
| `usuario_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `created_at` | DateTime tz | NN |

## 6. Panes

### 6.1 `sistemas_ata`

Tabela de apoio dos sistemas ATA. Somente leitura pela API.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `codigo` | String(10) | UNIQUE · NN |
| `descricao` | String(100) | NN |
| `ativo` | bool | NN · =True |

### 6.2 `panes`

Discrepâncias registradas. `ativo=false` é a lixeira.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `codigo` | String(20) | UNIQUE · NN. Exemplo: `012/ELT/26` |
| `oficina_origem` | String(10) | FK→oficinas.sigla(RESTRICT) · NN |
| `oficina_resolveu` | String(10) | FK→oficinas.sigla(RESTRICT) |
| `aeronave_id` | UUID | FK→aeronaves.id(RESTRICT) · NN |
| `status` | String(20) | NN · =ABERTA |
| `sistema_ata_id` | UUID | FK→sistemas_ata.id(RESTRICT) |
| `descricao` | Text | NN · =AGUARDANDO EDICAO |
| `data_abertura` | DateTime tz | NN |
| `data_conclusao` | DateTime tz | — |
| `observacao_conclusao` | Text | — |
| `comentarios` | Text | — |
| `ativo` | bool | NN · =True |
| `criado_por_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `concluido_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

O número do código é gravado na abertura, com uma sequência por oficina e por ano (`APP_TIMEZONE`). A pane excluída conta, e a mudança de oficina não altera o código.

### 6.2.1 `pane_oficinas` e `pane_mudancas`

`pane_oficinas` (`pane_id` + `oficina`, PK) diz quais oficinas estão com a pane: uma, ou as duas quando ela é em conjunto. `pane_mudancas` guarda cada troca e não é alterada depois.

| Coluna de `pane_mudancas` | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `pane_id` | UUID | FK→panes.id(CASCADE) · NN |
| `de`, `para` | String(60) | NN. Siglas separadas por vírgula |
| `motivo` | Text | NN. O que já foi testado |
| `usuario_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `created_at` | DateTime tz | NN |

### 6.3 `anexos`

Arquivos das panes.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `pane_id` | UUID | FK→panes.id(CASCADE) · NN |
| `caminho_arquivo` | String(500) | NN |
| `tipo` | String(20) | NN · =IMAGEM |
| `created_at` | DateTime tz | NN |

### 6.4 `pane_responsaveis`

Militares vinculados a cada pane.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `pane_id` | UUID | FK→panes.id(CASCADE) · NN |
| `usuario_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `papel` | String(30) | NN |
| `created_at` | DateTime tz | NN |

Restrições: UNIQUE(pane_id, usuario_id).

## 7. Equipamentos

### 7.1 `modelos_equipamento`

Catálogo de Part Numbers.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `part_number` | String(50) | UNIQUE · NN |
| `nome_generico` | String(100) | NN |
| `descricao` | String(500) | — |
| `oficina` | String(10) | FK→oficinas.sigla(RESTRICT) · NN · índice. Posições, itens, instalações e vencimentos herdam |
| `created_at` | DateTime tz | NN |

### 7.2 `slots_inventario`

Posições físicas da aeronave. A frota é de tipo único: os slots valem para todas.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `nome_posicao` | String(100) | NN |
| `sistema` | String(50) | NN |
| `posicao_xlsx` | String(20) | NN |
| `modelo_id` | UUID | FK→modelos_equipamento.id(RESTRICT) · NN |
| `descricao` | String(200) | — |
| `ordem_exibicao` | int | — |
| `ativo` | bool | NN · =True |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

Restrições: UNIQUE(nome_posicao, sistema).

### 7.3 `itens_equipamento`

Itens físicos com número de série.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `modelo_id` | UUID | FK→modelos_equipamento.id(RESTRICT) · NN |
| `numero_serie` | String(100) | NN |
| `status` | String(20) | NN · =ATIVO |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

Restrições: UNIQUE(modelo_id, numero_serie).

### 7.4 `instalacoes`

Histórico de instalação. Linha com `data_remocao` nula é a instalação ativa.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `item_id` | UUID | FK→itens_equipamento.id · NN |
| `aeronave_id` | UUID | FK→aeronaves.id · NN |
| `slot_id` | UUID | FK→slots_inventario.id · NN |
| `usuario_id` | UUID | FK→usuarios.id |
| `data_instalacao` | Date | NN |
| `data_remocao` | Date | — |
| `removido_em` | DateTime tz | — |
| `removido_por_id` | UUID | FK→usuarios.id |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

Restrições: Índice único parcial `uq_instalacao_ativa_por_slot_aeronave` em (slot_id, aeronave_id), onde `data_remocao IS NULL`.

### 7.5 `auditoria_dados_mestres`

Trilha de alterações em slots, PNs e itens, com valores antes e depois.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `entidade` | String(30) | NN |
| `entidade_id` | UUID | NN |
| `acao` | String(10) | NN |
| `valores_anteriores` | JSON | — |
| `valores_novos` | JSON | — |
| `justificativa` | String(500) | — |
| `usuario_id` | UUID | FK→usuarios.id(RESTRICT) |
| `ip_origem` | String(45) | — |
| `criado_em` | DateTime tz | NN |

## 8. Vencimentos

### 8.1 `tipos_controle`

Tipos de controle periódico (CRI, TBV etc.).

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `nome` | String(10) | UNIQUE · NN |
| `descricao` | String(300) | — |
| `dias_aviso` | Integer | NN · =30 · dias antes do prazo para `VENCENDO` |
| `created_at` | DateTime tz | NN |

### 8.2 `equipamento_controles`

Regra de periodicidade por PN e tipo de controle.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `modelo_id` | UUID | FK→modelos_equipamento.id(CASCADE) · NN |
| `tipo_controle_id` | UUID | FK→tipos_controle.id(CASCADE) · NN |
| `periodicidade_meses` | int | NN |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |
| `alterado_por_id` | UUID | FK→usuarios.id |

Restrições: UNIQUE(modelo_id, tipo_controle_id).

### 8.3 `controle_vencimentos`

Controle efetivo de cada item.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `item_id` | UUID | FK→itens_equipamento.id · NN |
| `tipo_controle_id` | UUID | FK→tipos_controle.id · NN |
| `data_ultima_exec` | Date | — |
| `data_vencimento` | Date | — |
| `status` | String(20) | NN · =OK |
| `origem` | String(20) | NN · =PADRAO |
| `executado_por_id` | UUID | FK→usuarios.id |
| `created_at` | DateTime tz | NN |

Restrições: UNIQUE(item_id, tipo_controle_id).

### 8.4 `execucoes_vencimento_historico`

Histórico de execuções. Só recebe inclusões.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `controle_id` | UUID | FK→controle_vencimentos.id · NN |
| `data_execucao` | Date | NN |
| `data_vencimento_calculada` | Date | NN |
| `periodicidade_meses` | int | NN |
| `executado_por_id` | UUID | FK→usuarios.id |
| `observacao` | String(500) | — |
| `registrado_em` | DateTime tz | NN |

### 8.5 `prorrogacoes_vencimento`

Extensões de prazo concedidas.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `controle_id` | UUID | FK→controle_vencimentos.id · NN |
| `numero_documento` | String(50) | NN |
| `data_concessao` | Date | NN |
| `data_nova_vencimento` | Date | NN |
| `dias_adicionais` | int | NN |
| `motivo` | String(500) | — |
| `observacao` | String(500) | — |
| `registrado_por_id` | UUID | FK→usuarios.id |
| `ativo` | bool | NN · =True |
| `created_at` | DateTime tz | NN |

Restrições: Índice único parcial `uq_prorrogacao_ativa_por_controle` em (controle_id), onde `ativo = 1`.

Restrições: Índice único parcial em `controle_id`, onde `ativo = 1`: uma prorrogação ativa por controle.

## 9. Inspeções

### 9.1 `tipos_inspecao`

Tipos de inspeção (Y, 2Y, A etc.) e duração.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `codigo` | String(30) | UNIQUE · NN |
| `nome` | String(150) | NN |
| `descricao` | Text | — |
| `duracao_dias` | int | NN · =0 |
| `ativo` | bool | NN · =True |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

### 9.2 `tarefas_catalogo`

Catálogo global de tarefas.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `titulo` | String(200) | NN |
| `oficina` | String(10) | FK→oficinas.sigla(RESTRICT) · IX · NN |
| `descricao` | Text | — |
| `sistema` | String(100) | — |
| `manual` | String(100) | — |
| `codigo_tarefa` | String(60) | — |
| `ativa` | bool | NN · =True |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

### 9.3 `tarefas_template`

Tarefas que compõem cada tipo de inspeção.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `tipo_inspecao_id` | UUID | FK→tipos_inspecao.id(CASCADE) · NN |
| `tarefa_catalogo_id` | UUID | FK→tarefas_catalogo.id(RESTRICT) · NN |
| `ordem` | int | NN |
| `obrigatoria` | bool | NN · =True |
| `created_at` | DateTime tz | NN |

Restrições: UNIQUE(tipo_inspecao_id, ordem); UNIQUE(tipo_inspecao_id, tarefa_catalogo_id).

A ordem é única entre as tarefas de todas as oficinas. Reordenar as de uma usa só as posições que elas já ocupam.

### 9.4 `inspecoes`

Inspeções abertas nas aeronaves.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `aeronave_id` | UUID | FK→aeronaves.id(RESTRICT) · NN |
| `status` | String(20) | NN · =ABERTA |
| `data_abertura` | DateTime tz | NN |
| `data_inicio` | DateTime tz | NN |
| `data_fim_prevista` | DateTime tz | — |
| `data_conclusao` | DateTime tz | — |
| `observacoes` | Text | — |
| `aberto_por_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `aberto_por_trigrama` | String(10) | — |
| `concluido_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `concluido_por_trigrama` | String(10) | — |
| `data_cancelamento` | DateTime tz | — |
| `cancelado_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `cancelado_por_trigrama` | String(10) | — |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

### 9.5 `inspecao_evento_tipos`

Tipos aplicados a cada inspeção.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `inspecao_id` | UUID | FK→inspecoes.id(CASCADE) · NN |
| `tipo_inspecao_id` | UUID | FK→tipos_inspecao.id(CASCADE) · NN |

### 9.6 `inspecao_oficinas`

Oficinas que participam da inspeção e quando cada uma finalizou. A inspeção só passa a `CONCLUIDA` quando a última finaliza.

| Coluna | Tipo | Restrições |
|---|---|---|
| `inspecao_id` | UUID | PK · FK→inspecoes.id(CASCADE) |
| `oficina` | String(10) | PK · FK→oficinas.sigla(RESTRICT) |
| `finalizada_em` | DateTime tz | — |
| `finalizada_por_id` | UUID | FK→usuarios.id(RESTRICT) |

### 9.7 `inspecao_tarefas`

Cópia das tarefas no momento da abertura, com a execução. A ordem recomeça em 1 em cada oficina.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `inspecao_id` | UUID | FK→inspecoes.id(CASCADE) · NN |
| `oficina` | String(10) | FK→oficinas.sigla(RESTRICT) · IX · NN |
| `tarefa_catalogo_id` | UUID | FK→tarefas_catalogo.id(SET NULL) |
| `ordem` | int | NN |
| `titulo` | String(200) | NN |
| `descricao` | Text | — |
| `sistema` | String(100) | — |
| `manual` | String(100) | — |
| `codigo_tarefa` | String(60) | — |
| `obrigatoria` | bool | NN · =True |
| `status` | String(20) | NN · =PENDENTE |
| `observacao_execucao` | Text | — |
| `executado_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `data_execucao` | DateTime tz | — |
| `lancado_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `pane_id` | UUID | FK→panes.id(SET NULL) |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

## 10. Calendário

### 10.1 `event_types`

Tipos de evento do calendário.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `name` | String(80) | UNIQUE · NN |
| `visibility_type` | String(20) | NN · =public |
| `color` | String(20) | NN |
| `private_color` | String(20) | — |
| `active` | bool | NN · =True |
| `created_at` | DateTime UTC | NN |
| `updated_at` | DateTime UTC | — |

### 10.2 `calendar_events`

Eventos do efetivo. Exclusão lógica por `deleted_at`.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `owner_user_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `created_by_user_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `event_type_id` | UUID | FK→event_types.id(RESTRICT) · NN |
| `start_date` | DateTime UTC | NN |
| `end_date` | DateTime UTC | NN |
| `notes` | Text | — |
| `created_at` | DateTime UTC | NN |
| `updated_at` | DateTime UTC | — |
| `deleted_at` | DateTime UTC | — |
| `deleted_by_user_id` | UUID | FK→usuarios.id(RESTRICT) |

## 11. Pedidos

### 11.1 `pedidos`

Pedidos de material. Sem vínculo com o catálogo de equipamentos, por decisão de projeto. A oficina vem do P/N ou da escolha de quem cadastra; em branco, o pedido é das duas.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `numero_pedido` | String(50) | UNIQUE · NN |
| `aeronave_id` | UUID | FK→aeronaves.id(RESTRICT) · NN |
| `part_number` | String(50) | NN |
| `nomenclatura` | String(100) | NN |
| `oficina` | String(10) | FK→oficinas.sigla(RESTRICT) · IX |
| `tipo_pedido` | String(20) | NN · =NORMAL |
| `numero_emergencia` | String(50) | — |
| `quantidade` | int | NN · =1 |
| `status` | String(20) | NN · =PENDENTE |
| `observacao` | String(1000) | — |
| `data_pedido` | Date | NN |
| `data_atendimento` | DateTime tz | — |
| `data_cancelamento` | DateTime tz | — |
| `motivo_cancelamento` | String(500) | — |
| `solicitante_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `atendido_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `cancelado_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `excluido_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `data_exclusao` | DateTime tz | — |
| `restaurado_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `data_restauracao` | DateTime tz | — |
| `ativo` | bool | NN · =True |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

## 12. Encarregado

### 12.1 `encarregado_ciencias`

Ciência dada a uma alteração. `registro_id` aponta para a linha de origem, sem chave estrangeira.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `categoria` | String(20) | NN |
| `evento` | String(20) | NN |
| `registro_id` | String(36) | NN |
| `usuario_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `dado_em` | DateTime tz | NN |
| `motivo` | String(30) | — · só no inventário |
| `observacao` | String(500) | — |

Restrições: UNIQUE(categoria, evento, registro_id).

Na troca de uma peça, a ciência da que saiu (`REMOCAO`) e a da que entrou (`INSTALACAO`) são gravadas juntas, com o mesmo motivo e observação.

## 13. Publicações avulsas

As sete tabelas do módulo antigo de manuais saíram na migration `b8e4d2c6a913`.

### 13.1 `publicacoes_avulsas`

Boletins e normas avulsas.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `tipo` | Enum(10) | NN |
| `numero` | String(60) | NN |
| `ano` | int | NN |
| `data_emissao` | Date | NN |
| `data_recebimento` | Date | NN |
| `emissor` | String(100) | NN |
| `titulo` | String(300) | NN |
| `ementa` | Text | NN |
| `sistema_ata_id` | UUID | FK→sistemas_ata.id(RESTRICT) |
| `status` | Enum(15) | NN · =VIGENTE |
| `substituida_por_id` | UUID | FK→publicacoes_avulsas.id(SET NULL) |
| `ativo` | bool | NN · =True |
| `cadastrada_por_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

Restrições: UNIQUE(tipo, numero, ano).

### 13.2 `publicacao_avulsa_anexos`

Arquivos das avulsas.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `avulsa_id` | UUID | FK→publicacoes_avulsas.id(CASCADE) · NN |
| `file_key` | String(500) | NN |
| `nome_original` | String(255) | NN |
| `tamanho_bytes` | int | NN |
| `principal` | bool | NN · =False |
| `created_at` | DateTime tz | NN |

### 13.3 `publicacao_avulsa_aeronaves`

Aplicabilidade da avulsa por aeronave. Sem nenhuma linha, vale para a frota inteira.

| Coluna | Tipo | Restrições |
|---|---|---|
| `avulsa_id` | UUID | PK · FK→publicacoes_avulsas.id(CASCADE) |
| `aeronave_id` | UUID | PK · FK→aeronaves.id(CASCADE) |

## 14. Manuais

O que cada militar guarda em `/manuais`. O catálogo, os links e o texto da busca ficam no índice do módulo (`var/manuais/indice`), fora do Alembic. `caminho` é o do acervo, com a caixa real; `titulo` e `manual` são cópias, para a lista continuar legível se o documento sair do acervo. Excluir o usuário apaga as linhas dele.

### 14.1 `manuais_favoritos`

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `usuario_id` | UUID | FK→usuarios.id(CASCADE) · NN |
| `tipo` | String(10) | NN; `manual`, `capitulo` ou `doc` |
| `caminho` | String(500) | NN |
| `titulo` | String(500) | NN |
| `manual` | String(100) | NN |
| `created_at` | DateTime UTC | NN |

Único por `usuario_id`, `tipo` e `caminho`.

### 14.2 `manuais_leituras`

Uma linha por documento, com a última leitura. Não é registro de cada abertura. Guarda até 500 por militar.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `usuario_id` | UUID | FK→usuarios.id(CASCADE) · NN |
| `caminho` | String(500) | NN |
| `titulo` | String(500) | NN |
| `manual` | String(100) | NN |
| `posicao` | String(100) | NN; página e zoom, no formato do PDF.js |
| `aberto_em` | DateTime UTC | NN |

Único por `usuario_id` e `caminho`.

### 14.3 `manuais_anotacoes`

Uma linha por realce, nota ou desenho.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `usuario_id` | UUID | FK→usuarios.id(CASCADE) · NN |
| `uid` | String(32) | NN; código gerado no navegador, que evita duplicar um envio repetido |
| `caminho` | String(500) | NN |
| `titulo` | String(500) | NN |
| `manual` | String(100) | NN |
| `pagina` | int | NN |
| `dados` | Text | NN; a anotação em JSON, no formato do PDF.js |
| `fingerprint` | String(100) | NN; identidade do PDF anotado, para avisar quando a revisão muda |
| `updated_at` | DateTime UTC | NN |

Único por `usuario_id` e `uid`.

## 15. Regras que dependem dos dados

- **Status da aeronave (RN-15):** `INATIVA` só muda pela reativação. Fora dela, inspeção ativa prevalece. Abrir pane grava `INDISPONIVEL`, mas a aeronave pode ser liberada à mão com a pane aberta. `ESTOCADA` é preservada quando uma pane é aberta e volta ao fim da inspeção. Regras completas em [`SPECS.md`](../core/SPECS.md).
- **Status de vencimento:** a coluna `controle_vencimentos.status` só é atualizada quando há execução. Todas as telas e PDFs usam o valor calculado na leitura, pela data e pela prorrogação ativa. Não use a coluna.
- **Herança de controles:** criar uma regra para um PN cria o controle nos itens existentes; um item novo herda as regras do seu PN.
- **Inspeção:** a abertura une as tarefas dos tipos escolhidos, das oficinas que participam, sem repetir título dentro da mesma oficina, e copia o conteúdo para `inspecao_tarefas`. Tarefa desativada no catálogo não entra. Mudanças posteriores no catálogo não alteram inspeções abertas.
- **DPE:** data de início mais a maior duração entre os tipos aplicados, com ajuste manual permitido.
- **Autoria da remoção:** `usuario_id` é quem instalou e `removido_por_id`, quem removeu. Nas remoções anteriores a 22/12/2026 só existe `usuario_id`, que pode ser qualquer um dos dois.

## 16. Como conferir este documento

```bash
python -m alembic heads       # deve mostrar c5e8a1d7f324
python -m alembic check       # aponta diferenças entre modelos e migrations
```
