# Modelo de Banco de Dados — SAA29

> **Sincronizado com o código em 23/12/2026.** As tabelas abaixo foram extraídas dos modelos SQLAlchemy.
> **Revisão do Alembic (head):** `c7f3a1e84d62` · **41 tabelas de domínio** · 50 migrations em cadeia linear.

## 1. Regras gerais

- O banco é **SQLite**, por decisão definitiva (RN-14 em `docs/ia/rules.ctx`). Não há plano de migração para PostgreSQL.
- `app/bootstrap/database.py` liga `foreign_keys=ON`, `journal_mode=WAL`, `synchronous=NORMAL` e `busy_timeout=15000`.
- Chaves primárias são UUID gerados na aplicação e gravados como 32 dígitos hexadecimais, sem hífens. `token_blacklist` usa o próprio `jti`.
- `created_at` e `updated_at` são preenchidos automaticamente.
- `aeronaves.status` guarda o **nome** do enum (`INSPECAO`), embora a API mostre o valor (`INSPEÇÃO`).
- O índice de busca das publicações (`var/publicacoes/catalog.<rotulo>.db`) é um SQLite à parte, fora do Alembic, e pode ser refeito por reindexação.
- O banco local está em uso: faça uma cópia do arquivo antes de qualquer migração ou ajuste manual.

**Legenda:** PK = chave primária · FK→ = chave estrangeira, com a ação de exclusão entre parênteses · NN = obrigatório · `=x` = valor padrão.

## 2. Domínios

| Domínio | Módulo | Tabelas |
|---|---|---|
| Autenticação | `app/modules/auth` | `usuarios`, `token_blacklist`, `token_refresh` |
| Aeronaves | `app/modules/aeronaves` | `aeronaves` |
| Panes | `app/modules/panes` | `sistemas_ata`, `panes`, `anexos`, `pane_responsaveis` |
| Equipamentos | `app/modules/equipamentos` | `modelos_equipamento`, `slots_inventario`, `itens_equipamento`, `instalacoes`, `auditoria_dados_mestres` |
| Vencimentos | `app/modules/vencimentos` | `tipos_controle`, `equipamento_controles`, `controle_vencimentos`, `execucoes_vencimento_historico`, `prorrogacoes_vencimento` |
| Inspeções | `app/modules/inspecoes` | `tipos_inspecao`, `tarefas_catalogo`, `tarefas_template`, `inspecoes`, `inspecao_evento_tipos`, `inspecao_tarefas` |
| Calendário | `app/modules/calendario` | `event_types`, `calendar_events` |
| Pedidos | `app/modules/pedidos` | `pedidos` |
| Encarregado | `app/modules/encarregado` | `encarregado_ciencias` |
| Publicações | `app/modules/publicacoes` | `manuais_edicoes`, `manuais`, `manuais_documentos`, `manuais_fim_map`, `publicacoes_acessos`, `publicacoes_avulsas`, `publicacao_avulsa_anexos`, `publicacao_avulsa_aeronaves`, `publicacoes_favoritos`, `publicacoes_upload_jobs` |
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
| `horas_voo_total` | Float | NN · =0.0 |
| `data_inicio_operacao` | Date | — |
| `horas_atualizadas_em` | DateTime tz | — |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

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

### 9.6 `inspecao_tarefas`

Cópia das tarefas no momento da abertura, com a execução.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `inspecao_id` | UUID | FK→inspecoes.id(CASCADE) · NN |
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

Pedidos de material. Sem vínculo com o catálogo de equipamentos, por decisão de projeto.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `numero_pedido` | String(50) | UNIQUE · NN |
| `aeronave_id` | UUID | FK→aeronaves.id(RESTRICT) · NN |
| `part_number` | String(50) | NN |
| `nomenclatura` | String(100) | NN |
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

Restrições: UNIQUE(categoria, evento, registro_id).

## 13. Publicações

### 13.1 `manuais_edicoes`

Edições do acervo. Só uma pode estar `VIGENTE`.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `rotulo` | String(20) | UNIQUE · NN |
| `data_publicacao` | DateTime tz | NN |
| `snapshot_key` | String(255) | — |
| `hash_sha256` | String(64) | — |
| `status` | Enum(20) | NN · =AGUARDANDO_ATIVACAO |
| `publicado_por_id` | UUID | FK→usuarios.id(RESTRICT) |
| `relatorio_diff` | Text | — |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

Restrições: Índice único parcial `uq_manuais_edicoes_vigente_unica` em (status), onde `status = 'VIGENTE'`.

### 13.2 `manuais`

Manuais de cada edição, separados por origem.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `edicao_id` | UUID | FK→manuais_edicoes.id(CASCADE) · NN |
| `codigo` | String(40) | NN |
| `origem` | Enum(20) | NN · =MANUTENCAO |
| `descricao_pt` | String(200) | NN |
| `categoria` | String(60) | NN · =Outros |
| `path` | String(255) | NN |
| `revisao` | String(10) | — |
| `revisao_data` | Date | — |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

Restrições: UNIQUE(edicao_id, origem, codigo).

### 13.3 `manuais_documentos`

PDFs de cada manual.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `manual_id` | UUID | FK→manuais.id(CASCADE) · NN |
| `capitulo` | String(80) | NN |
| `ata_codigo` | String(4) | — |
| `file_key` | String(500) | NN |
| `titulo` | String(300) | NN |
| `sort_order` | int | NN · =9999 |
| `paginas` | int | — |
| `has_text` | bool | NN · =True |
| `revision_status` | Enum(20) | NN · =DESCONHECIDO |
| `hash_sha256` | String(64) | — |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | — |

Restrições: UNIQUE(manual_id, file_key).

### 13.4 `manuais_fim_map`

Mensagem CAS/EICAS para procedimento do FIM, por edição.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `edicao_id` | UUID | FK→manuais_edicoes.id(CASCADE) · NN |
| `mensagem` | String(20) | NN |
| `procedimento` | String(30) | NN |
| `documento_id` | UUID | FK→manuais_documentos.id(SET NULL) |

Restrições: UNIQUE(edicao_id, mensagem).

### 13.5 `publicacoes_acessos`

Auditoria de abertura de documentos.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `usuario_id` | UUID | FK→usuarios.id(CASCADE) · NN |
| `documento_id` | UUID | FK→manuais_documentos.id(SET NULL) |
| `documento_titulo` | String(300) | NN |
| `edicao_id` | UUID | FK→manuais_edicoes.id(RESTRICT) · NN |
| `pagina` | int | — |
| `quando` | DateTime tz | NN |

### 13.6 `publicacoes_avulsas`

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

### 13.7 `publicacao_avulsa_anexos`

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

### 13.8 `publicacao_avulsa_aeronaves`

Aplicabilidade da avulsa por aeronave.

| Coluna | Tipo | Restrições |
|---|---|---|
| `avulsa_id` | UUID | PK · FK→publicacoes_avulsas.id(CASCADE) |
| `aeronave_id` | UUID | PK · FK→aeronaves.id(CASCADE) |

### 13.9 `publicacoes_favoritos`

Favoritos de cada usuário: um documento ou uma avulsa.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `usuario_id` | UUID | FK→usuarios.id(CASCADE) · NN |
| `documento_id` | UUID | FK→manuais_documentos.id(CASCADE) |
| `avulsa_id` | UUID | FK→publicacoes_avulsas.id(CASCADE) |
| `created_at` | DateTime tz | NN |

Restrições: UNIQUE(usuario_id, avulsa_id); UNIQUE(usuario_id, documento_id).

### 13.10 `publicacoes_upload_jobs`

Envio e processamento de edições. Só um pode estar ativo.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `rotulo` | String(20) | NN |
| `status` | Enum(24) | NN · =ENVIANDO |
| `modo_processamento` | Enum(8) | NN · =AGENDADO |
| `etapa` | String(100) | — |
| `progresso_pct` | int | NN · =0 |
| `erro` | Text | — |
| `file_key` | String(500) | NN |
| `upload_id_r2` | String(200) | — |
| `tamanho_declarado` | bigint | NN · =0 |
| `edicao_id` | UUID | FK→manuais_edicoes.id(SET NULL) |
| `criado_por_id` | UUID | FK→usuarios.id(RESTRICT) · NN |
| `processo_pid` | int | — |
| `created_at` | DateTime tz | NN |
| `updated_at` | DateTime tz | NN |

Restrições: Índice único parcial `uq_publicacoes_upload_jobs_ativo_unico`, onde `status IN ('ENVIANDO', 'AGUARDANDO_PROCESSAMENTO', 'PROCESSANDO')`.

## 14. Manuais

O que cada militar guarda em `/manuais`. O catálogo, os links e o texto da busca ficam no índice do módulo (`var/manuais/indice`), fora do Alembic. `caminho` é o do acervo, com a caixa real; `titulo` e `manual` são cópias, para a lista continuar legível se o documento sair do acervo. Excluir o usuário apaga as linhas dele.

### 14.1 `manuais_favoritos`

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `usuario_id` | UUID | NN, FK→`usuarios.id` (CASCADE) |
| `tipo` | VARCHAR | NN; `manual`, `capitulo` ou `doc` |
| `caminho`, `titulo`, `manual` | VARCHAR | NN |
| `created_at` | DATETIME | NN |

Único por `usuario_id`, `tipo` e `caminho`.

### 14.2 `manuais_leituras`

Uma linha por documento, com a última leitura. Não é registro de cada abertura. Guarda até 500 por militar.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `usuario_id` | UUID | NN, FK→`usuarios.id` (CASCADE) |
| `caminho`, `titulo`, `manual` | VARCHAR | NN |
| `posicao` | VARCHAR | NN; página e zoom, no formato do PDF.js |
| `aberto_em` | DATETIME | NN |

Único por `usuario_id` e `caminho`.

### 14.3 `manuais_anotacoes`

Uma linha por realce, nota ou desenho.

| Coluna | Tipo | Restrições |
|---|---|---|
| `id` | UUID | PK |
| `usuario_id` | UUID | NN, FK→`usuarios.id` (CASCADE) |
| `uid` | VARCHAR | NN; código gerado no navegador, que evita duplicar um envio repetido |
| `caminho`, `titulo`, `manual` | VARCHAR | NN |
| `pagina` | INTEGER | NN |
| `dados` | TEXT | NN; a anotação em JSON, no formato do PDF.js |
| `fingerprint` | VARCHAR | NN; identidade do PDF anotado, para avisar quando a revisão muda |
| `updated_at` | DATETIME | NN |

Único por `usuario_id` e `uid`.

## 15. Regras que dependem dos dados

- **Status da aeronave (RN-15):** `INATIVA` só muda pela reativação. Fora dela, inspeção ativa prevalece. Abrir pane grava `INDISPONIVEL`, mas a aeronave pode ser liberada à mão com a pane aberta. `ESTOCADA` é preservada quando uma pane é aberta e volta ao fim da inspeção. Regras completas em [`SPECS.md`](../core/SPECS.md).
- **Status de vencimento:** a coluna `controle_vencimentos.status` só é atualizada quando há execução. Todas as telas e PDFs usam o valor calculado na leitura, pela data e pela prorrogação ativa. Não use a coluna.
- **Herança de controles:** criar uma regra para um PN cria o controle nos itens existentes; um item novo herda as regras do seu PN.
- **Inspeção:** a abertura une as tarefas dos tipos escolhidos, sem repetir, e copia o conteúdo para `inspecao_tarefas`. Tarefa desativada no catálogo não entra. Mudanças posteriores no catálogo não alteram inspeções abertas.
- **DPE:** data de início mais a maior duração entre os tipos aplicados, com ajuste manual permitido.
- **Autoria da remoção:** `usuario_id` é quem instalou e `removido_por_id`, quem removeu. Nas remoções anteriores a 22/12/2026 só existe `usuario_id`, que pode ser qualquer um dos dois.

## 16. Como conferir este documento

```bash
python -m alembic heads       # deve mostrar c7f3a1e84d62
python -m alembic check       # aponta diferenças entre modelos e migrations
```

Divergência conhecida: `docs/backlog/modulo_publicacoes/divergencia_schema_upload_jobs.md`.
