# Referência da API — SAA29

> **Sincronizado com o código em 24/12/2026** (branch `development`). As tabelas foram extraídas das rotas registradas em `app/bootstrap/main.py`, com a permissão efetiva de cada uma.
> Falhas conhecidas da API estão em [`../backlog/achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md).

## 1. Visão geral

- URL local: `http://localhost:8000`
- Autenticação: header `Authorization: Bearer <JWT>` ou cookie HttpOnly `saa29_token`, nessa ordem
- Toda gravação (`POST`, `PUT`, `PATCH` e `DELETE`) exige o cookie `fastapi-csrf-token` e o header `X-CSRF-Token`, inclusive com `Bearer` e no login
- `/docs`, `/redoc` e `/openapi.json` estão desativados, porque dependem de recursos que a CSP proíbe (LC-12)

**Perfis:** Man = MANTENEDOR, Enc = ENCARREGADO, Insp = INSPETOR, Adm = ADMINISTRADOR. "Todos" significa qualquer usuário autenticado. A matriz por função está em [`RBAC.md`](RBAC.md).

| Código | Significado |
|---|---|
| `200` / `201` / `204` | Sucesso / criado / sem conteúdo |
| `400` | Requisição inválida |
| `401` | Não autenticado, token inválido, senha errada ou conta bloqueada |
| `403` | Sem permissão ou falha de CSRF |
| `404` | Não encontrado |
| `409` | Conflito com regra de negócio |
| `422` | Dados fora do schema |
| `429` | Limite de requisições |
| `503` | Índice dos manuais danificado |

## 2. Autenticação e usuários

Base: `/auth`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| POST | `/auth/login` | Público | Login de usuário |
| POST | `/auth/refresh` | Público | Refresh access token |
| POST | `/auth/logout` | Público | Sair, mesmo com a sessão vencida (`204`) |
| GET | `/auth/me` | Todos | Dados do usuário autenticado, com as oficinas dele |
| POST | `/auth/usuarios` | Adm | Criar novo usuário no efetivo |
| GET | `/auth/usuarios` | Todos | Listar efetivo |
| PUT | `/auth/usuarios/senha` | Todos | Alterar senha do usuário autenticado |
| PUT | `/auth/usuarios/{usuario_id}/senha` | Adm | Redefinir senha de um usuário (Admin) |
| PUT | `/auth/usuarios/{usuario_id}` | Adm | Atualizar dados de um usuário (Admin) |
| DELETE | `/auth/usuarios/{usuario_id}` | Adm | Desativar usuário do efetivo (Admin) |
| POST | `/auth/usuarios/{usuario_id}/restaurar` | Adm | Reativar usuário do efetivo (Admin) |

- O login recebe `application/x-www-form-urlencoded` (`username`, `password`), devolve o access token e o refresh token e grava os cookies HttpOnly `saa29_token` (15 min) e `saa29_refresh_token` (7 dias).
- Limites: login conforme `AUTH_LOGIN_RATE_LIMIT` (padrão 5/min), renovação 20/min, troca da própria senha 5/min.
- Cinco senhas erradas seguidas bloqueiam a conta por 15 minutos. A resposta é o mesmo 401 da senha errada, para não revelar que a conta existe. Em `APP_ENV=development` o bloqueio fica desligado.
- O refresh token é rotacionado a cada uso. O reuso de um token já trocado revoga todas as sessões do usuário; nos primeiros 30 segundos responde só 409, porque pode ser outra aba.
- Trocar ou redefinir a senha invalida na hora os access tokens emitidos com a anterior.

### Oficinas

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/oficinas/` | Todos | Oficinas ativas. `?todas=true` inclui as inativas (Adm) |
| PUT | `/oficinas/{sigla}` | Adm | Ativar ou desativar. Uma precisa ficar ativa, e a que tem inspeção por finalizar não sai (`409`) |

- Criar e editar usuário aceitam `oficinas` (onde atua) e `consultas` (`[{oficina, janela}]`). Com mais de uma oficina ativa, `oficinas` é obrigatório ao criar.

**Acesso por oficina.** O registro de outra oficina responde `404`; quem só consulta recebe `403` ao alterar. As listas aceitam `?oficina=ELT`, que pode repetir (`?oficina=ELT&oficina=ELE`) e só estreita o resultado ([ADR-007](adr/007-oficinas.md)).

## 3. Efetivo (indisponibilidades)

Lançadas no Calendário. Consulta: `GET /api/v1/calendario/indisponiveis`.

## 4. Aeronaves

Base: `/aeronaves`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/aeronaves/` | Todos | Listar aeronaves, com as oficinas que têm pane aberta |
| POST | `/aeronaves/` | Adm | Cadastrar aeronave |
| GET | `/aeronaves/horas` | Todos | Última leitura de horas de voo de cada aeronave em uso |
| POST | `/aeronaves/horas` | Enc, Adm | Lançar as leituras de um dia, de uma ou mais aeronaves |
| GET | `/aeronaves/{aeronave_id}/horas` | Todos | Histórico das leituras da aeronave |
| GET | `/aeronaves/{aeronave_id}` | Todos | Detalhar aeronave |
| PUT | `/aeronaves/{aeronave_id}` | Adm | Atualizar aeronave |
| PATCH | `/aeronaves/{aeronave_id}/status` | Enc, Adm | Mudar a situação da aeronave, inclusive inativar e reativar |
| POST | `/aeronaves/{aeronave_id}/toggle-status` | Enc, Adm | Alternar status operacional da aeronave |

- `data_inicio_operacao` é opcional e só informativa.
- `PUT` com `status`: `409` se houver inspeção ativa, ou se a situação atual ou a nova for `INATIVA`.
- `PATCH .../status`: ao reativar, vale a situação pedida, exceto com inspeção ativa, quando volta em `INSPEÇÃO`. As telas usam esta rota.
- `POST /aeronaves/horas` grava todas as leituras ou nenhuma. Número menor que o anterior exige `confirmar_menor`; data anterior à última leitura responde `409`. O cadastro da aeronave não aceita horas.
- `toggle-status` não tem corpo: inativa a aeronave, mesmo em inspeção, ou a reativa com a situação recalculada.

## 5. Equipamentos e inventário

Base: `/equipamentos`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/equipamentos/` | Todos | Listar equipamentos |
| POST | `/equipamentos/` | Adm | Cadastrar equipamento |
| GET | `/equipamentos/auditoria` | Adm | Consultar trilha de auditoria de dados mestres |
| GET | `/equipamentos/{equipamento_id}` | Todos | Detalhar equipamento (PN) |
| PATCH | `/equipamentos/{equipamento_id}` | Adm | Atualizar equipamento |
| DELETE | `/equipamentos/{equipamento_id}` | Adm | Excluir equipamento |
| GET | `/equipamentos/slots/` | Todos | Listar todos os slots configurados |
| POST | `/equipamentos/slots/` | Adm | Configurar novo slot/posição |
| PATCH | `/equipamentos/slots/{slot_id}` | Adm | Atualizar slot |
| POST | `/equipamentos/slots/{slot_id}/remover` | Adm | Excluir slot (exige justificativa) |
| POST | `/equipamentos/slots/{slot_id}/inativar` | Adm | Inativar slot |
| POST | `/equipamentos/slots/{slot_id}/reativar` | Adm | Reativar slot |
| GET | `/equipamentos/slots/{slot_id}/ocupacao` | Adm | Aeronaves que ocupam o slot |
| GET | `/equipamentos/itens/` | Todos | Listar itens |
| POST | `/equipamentos/itens/` | Adm | Cadastrar item (herda controles do equipamento) |
| PATCH | `/equipamentos/itens/{item_id}` | Adm | Atualizar item |
| POST | `/equipamentos/itens/{item_id}/excluir` | Adm | Excluir item do cadastro (exige justificativa) |
| POST | `/equipamentos/itens/{item_id}/instalar` | Man, Enc, Adm | Instalar item em aeronave |
| PATCH | `/equipamentos/instalacoes/{instalacao_id}/remover` | Man, Enc, Adm | Registrar remoção de item |
| GET | `/equipamentos/inventario/historico` | Todos | Listar últimas alterações no inventário |
| GET | `/equipamentos/inventario/export` | Todos | Exportar relatório de inventário de aeronave (CSV/XLSX) |
| GET | `/equipamentos/inventario/{aeronave_id}` | Todos | Listar inventário da aeronave |
| POST | `/equipamentos/inventario/ajuste` | Man, Enc, Adm | Ajustar (sincronizar) S/N de uma aeronave/equipamento |
| POST | `/equipamentos/inventario/conferencia-siloms` | Todos | Conferir o inventário com a planilha do SILOMS (somente leitura) |
| POST | `/equipamentos/inventario/upload-xlsx/preview` | Enc, Adm | Obter prévia do inventário via XLSX |
| POST | `/equipamentos/inventario/upload-xlsx/process` | Enc, Adm | Processar e persistir inventário via XLSX |

- **Oficina:** é a do P/N; posição, item e instalação seguem a dele. `PATCH /equipamentos/{equipamento_id}` com `oficina` leva tudo junto, inclusive os P/N equivalentes, listados em `equivalentes_movidos`. Item de uma oficina não entra em posição de outra.
- **Planilha do SILOMS:** cada um confere as posições das oficinas que vê e carrega só as das oficinas em que atua.
- As exclusões de slot e de item usam `POST` porque exigem justificativa no corpo.
- Toda alteração de slot, PN e item grava uma linha em `auditoria_dados_mestres`.
- A importação XLSX tem duas etapas: `preview` devolve um `preview_token` assinado (15 min) e `process` só aceita as posições daquela prévia que estavam na planilha.
- No ajuste, transferir um item já instalado exige `forcar_transferencia`. A posição de origem fica desinstalada.

## 6. Vencimentos

Base: `/vencimentos`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/vencimentos/tipos-controle` | Todos | Listar tipos de controle |
| POST | `/vencimentos/tipos-controle` | Adm | Criar tipo de controle |
| PUT | `/vencimentos/tipos-controle/{tipo_id}` | Adm | Atualizar tipo de controle |
| GET | `/vencimentos/regras` | Todos | Listar todas as regras de periodicidade por equipamento |
| POST | `/vencimentos/regras` | Adm | Associar tipo de controle a equipamento com periodicidade |
| DELETE | `/vencimentos/regras/{modelo_id}/{tipo_controle_id}` | Adm | Remover regra de periodicidade |
| GET | `/vencimentos/itens/{item_id}` | Todos | Listar controles de um item |
| PATCH | `/vencimentos/{vencimento_id}/executar` | Man, Enc, Adm | Registrar execução de controle de vencimento |
| GET | `/vencimentos/{vencimento_id}/historico` | Todos | Histórico imutável de execuções de um controle de vencimento |
| POST | `/vencimentos/{vencimento_id}/prorrogar` | Enc, Insp, Adm | Conceder prorrogação de prazo (Engenharia) |
| DELETE | `/vencimentos/{vencimento_id}/prorrogar` | Enc, Insp, Adm | Cancelar prorrogação ativa |
| GET | `/vencimentos/matriz` | Todos | Visão matricial de vencimentos (Frota x Slot x Controle) |

- O status é calculado na leitura: `VENCENDO` a partir de `dias_aviso` do tipo de controle (padrão 30) ou de 7 dias do fim da prorrogação.
- O controle segue a oficina do P/N. O histórico e os controles de um item de outra oficina respondem com lista vazia, como os de um id que não existe.
- `executar` com data anterior à última execução exige `confirmar_retroativa` e `observacao`; sem eles, responde `409`.
- `prorrogar` soma os dias (1 a 365) ao prazo que está valendo. O `DELETE` devolve em `prorrogado_ate` a prorrogação anterior, se ela voltar a valer.
- Registrar uma execução desativa a prorrogação ativa e grava o histórico, que não é alterado depois.

## 7. Panes

Base: `/panes`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/panes/sistemas` | Todos | Sistemas ATA ativos, primeiro os cinco mais usados pela oficina |
| POST | `/panes/` | Todos | Registrar nova pane |
| GET | `/panes/` | Todos | Listar panes |
| GET | `/panes/export` | Todos | Exportar relatório de panes (CSV/XLSX) |
| GET | `/panes/{pane_id}` | Todos | Detalhar pane |
| PUT | `/panes/{pane_id}` | Todos | Editar pane |
| POST | `/panes/{pane_id}/concluir` | Todos | Concluir pane |
| POST | `/panes/{pane_id}/oficinas` | Enc, Insp, Adm | Mudar as oficinas que estão com a pane |
| POST | `/panes/{pane_id}/anexos` | Todos | Upload de anexo com processamento em background |
| GET | `/panes/{pane_id}/anexos` | Todos | Listar anexos da pane |
| DELETE | `/panes/{pane_id}/anexos/{anexo_id}` | Enc, Adm | Remover anexo da pane |
| GET | `/panes/{pane_id}/anexos/{anexo_id}/download` | Todos | Baixar anexo autenticado |
| POST | `/panes/{pane_id}/responsaveis` | Todos | Adicionar responsável à pane |
| DELETE | `/panes/{pane_id}` | Enc, Adm | Soft delete de pane |
| POST | `/panes/{pane_id}/restaurar` | Enc, Adm | Restaurar pane excluída |

- `PUT /panes/{pane_id}`: `descricao` e `sistema_ata_id` só podem ser alterados por Enc, Insp e Adm. `status` não é aceito; use `concluir`.
- `sistema_ata_id: null` retira o sistema da pane. Campo ausente não muda nada. Código inexistente ou inativo responde `404`.
- O responsável é informado só por `usuario_id` e precisa estar ativo (`409`).
- `GET /panes/` devolve o total do filtro em `X-Total-Count`. `data_inicio` e `data_fim` são dias da unidade.
- Exportação limitada a 10/min. O sistema afetado é informado por `sistema_ata_id`, da lista `GET /panes/sistemas`.
- **Oficinas:** veem a pane a oficina que está com ela, a de origem e quem tem consulta. Só altera quem atua na que está com ela.
  - Abrir aceita `oficina` e `em_conjunto_com`. Quem atua em uma só não precisa informar; quem atua em duas, sim (`422`).
  - Mudar pede `oficinas` e `motivo`. O código não muda, e sai o responsável que não atua em nenhuma das novas.
  - Concluir pede `oficina` a quem atua nas duas que estão com a pane.
  - `?passadas=true` lista as que a oficina abriu e passou à outra.

## 8. Inspeções

Base: `/inspecoes`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/inspecoes/tipos` | Todos | Listar tipos de inspeção |
| POST | `/inspecoes/tipos` | Enc, Adm | Criar tipo de inspeção |
| PATCH | `/inspecoes/tipos/{tipo_id}` | Enc, Adm | Atualizar tipo de inspeção (parcial) |
| PUT | `/inspecoes/tipos/{tipo_id}` | Enc, Adm | Atualizar tipo de inspeção |
| DELETE | `/inspecoes/tipos/{tipo_id}` | Enc, Adm | Desativar tipo de inspeção |
| GET | `/inspecoes/tarefas-catalogo` | Todos | Listar tarefas do catálogo |
| POST | `/inspecoes/tarefas-catalogo` | Enc, Adm | Criar tarefa no catálogo |
| PUT | `/inspecoes/tarefas-catalogo/{tarefa_id}` | Enc, Adm | Atualizar tarefa no catálogo |
| DELETE | `/inspecoes/tarefas-catalogo/{tarefa_id}` | Enc, Adm | Desativar tarefa no catálogo |
| GET | `/inspecoes/tipos/{tipo_id}/tarefas` | Todos | Listar tarefas template de um tipo |
| POST | `/inspecoes/tipos/{tipo_id}/tarefas` | Enc, Adm | Adicionar tarefa template |
| PUT | `/inspecoes/tarefas-template/{tarefa_id}` | Enc, Adm | Atualizar tarefa template |
| DELETE | `/inspecoes/tarefas-template/{tarefa_id}` | Enc, Adm | Remover tarefa template |
| PATCH | `/inspecoes/tipos/{tipo_id}/tarefas/reordenar` | Enc, Adm | Reordenar tarefas template |
| PUT | `/inspecoes/tarefas/{tarefa_id}` | Todos | Atualizar tarefa de inspeção |
| GET | `/inspecoes/` | Todos | Listar inspeções |
| GET | `/inspecoes/export` | Todos | Exportar relatório de inspeções (CSV/XLSX) |
| GET | `/inspecoes/{inspecao_id}/pdf` | Todos | Gerar PDF da Ordem de Inspeção (OS) |
| GET | `/inspecoes/{inspecao_id}/checklist` | Todos | Gerar PDF do Checklist da Inspeção |
| GET | `/inspecoes/{inspecao_id}` | Todos | Detalhar inspeção |
| POST | `/inspecoes/` | Enc, Insp, Adm | Abrir inspeção |
| PUT | `/inspecoes/{inspecao_id}` | Enc, Insp, Adm | Atualizar observações da inspeção |
| POST | `/inspecoes/{inspecao_id}/oficinas` | Enc, Insp, Adm | Incluir outra oficina na inspeção |
| POST | `/inspecoes/{inspecao_id}/finalizar` | Enc, Insp, Adm | Finalizar a parte de uma oficina |
| POST | `/inspecoes/{inspecao_id}/cancelar` | Enc, Insp, Adm | Cancelar inspeção |
| GET | `/inspecoes/{inspecao_id}/tarefas` | Todos | Listar tarefas de uma inspeção |
| POST | `/inspecoes/{inspecao_id}/tarefas` | Todos | Adicionar tarefa avulsa a inspeção |

- Não existe exclusão física: tipos e tarefas do catálogo são desativados.
- `GET /inspecoes/tipos` informa em `total_tarefas` quantas tarefas ativas cada tipo tem.
- `GET /inspecoes/` devolve até 200 por página e o total do filtro em `X-Total-Count`. `/inspecoes/export` traz todas.
- `PUT /inspecoes/tarefas/{tarefa_id}` atualiza a execução; a primeira tarefa resolvida leva a inspeção a `EM_ANDAMENTO`.
- `executado_por_id` é opcional e vale o usuário da sessão. Quem registrou aparece em `lancado_por`. O executor precisa atuar na oficina da tarefa.
- **Oficinas:** toda inspeção aparece para todas as oficinas, mas `tarefas` traz só as que a pessoa vê. `partes` lista as oficinas da inspeção: `finalizada_em`, `finalizada_por` e, para quem vê, `total_tarefas` e `tarefas_concluidas`.
- `POST /inspecoes/` recebe `oficinas`; com uma só ativa, pode faltar. `POST .../finalizar` recebe `{"oficina": "ELT"}`, dispensável para quem atua em uma só. A última a finalizar encerra a inspeção.
- `pdf` e `checklist` são de uma oficina por vez. Quem vê mais de uma informa `?oficina=`; sem isso, `409`.

## 9. Calendário

Base: `/api/v1/calendario`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/v1/calendario/tipos` | Todos | Listar tipos de evento |
| POST | `/api/v1/calendario/tipos` | Adm | Criar tipo de evento |
| PUT | `/api/v1/calendario/tipos/{type_id}` | Adm | Atualizar tipo de evento |
| DELETE | `/api/v1/calendario/tipos/{type_id}` | Adm | Excluir tipo de evento |
| GET | `/api/v1/calendario/indisponiveis` | Todos | Militares indisponíveis hoje (oculta eventos particulares de terceiros para Man e Insp) |
| GET | `/api/v1/calendario/eventos` | Todos | Listar eventos do período (censura eventos privados; agrega DPE e os vencimentos das oficinas que a pessoa vê) |
| POST | `/api/v1/calendario/eventos` | Todos | Criar evento |
| PUT | `/api/v1/calendario/eventos/{event_id}` | Todos | Atualizar evento (dono, Enc ou Adm) |
| DELETE | `/api/v1/calendario/eventos/{event_id}` | Todos | Excluir evento, com exclusão lógica (dono, Enc ou Adm) |

- Eventos privados de terceiros chegam censurados para quem não é Enc nem Adm.
- Data sem fuso é a hora da unidade. O período consultado vai até 366 dias.

## 10. Dashboard

Base: `/dashboard`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/dashboard/resumo` | Todos | Resumo do Dashboard Central |
| GET | `/dashboard/frota` | Todos | Frota agregada para o mobile |

- Cada card conta só as oficinas que a pessoa vê na janela dele. `panes` e `vencimentos` trazem `por_oficina`; a pane em conjunto conta uma vez no total e aparece nas duas partes.
- `/dashboard/frota` alimenta a tela inicial do mobile em uma única chamada.

## 11. Publicações

### Manuais

Base: `/manuais`. Todas as rotas exigem login. As que gravam mexem só no que é do militar da sessão e recusam com 409 a página aberta por outro (`X-Manuais-Usuario`).

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/manuais` | Todos | Tela inicial, por coleção |
| GET | `/manuais/manual/{pasta}` e `/manuais/manual/{pasta}/{capítulo}` | Todos | Capítulos e documentos de um manual |
| GET | `/manuais/doc/{caminho}` | Todos | Leitura do documento |
| GET | `/manuais/arquivo/{caminho}` | Todos | O PDF, inteiro ou em partes (`Range`) |
| GET | `/manuais/lado?a=&b=` | Todos | Duas telas lado a lado |
| GET | `/manuais/revisoes` e `/manuais/revisoes/{pasta}` | Todos | Revisão vigente e o que ela mudou |
| GET | `/manuais/busca` | Todos | Tela de busca |
| GET | `/manuais/api/busca` | Todos | Busca por palavra, código ATA, P/N ou código de falha |
| GET | `/manuais/api/sugestoes` | Todos | Sugestões enquanto se digita |
| GET | `/manuais/api/revisoes` | Todos | Revisões, em JSON |
| GET | `/manuais/api/destino` | Todos | Página e ponto a que um link leva |
| GET | `/manuais/api/links` | Todos | O que o documento cita e quem o cita |
| POST | `/manuais/api/itens` | Todos | Título e revisão de vários documentos. Só leitura |
| GET | `/manuais/favoritos`, `/recentes`, `/historico` e `/anotacoes` | O próprio | Telas do militar |
| PUT, DELETE | `/manuais/api/favoritos` | O próprio | Marca e desmarca (`tipo`, `caminho`) |
| PUT, DELETE | `/manuais/api/leituras` | O próprio | Registra a abertura ou a posição; apaga uma leitura (`doc`) ou todas |
| GET, PUT, DELETE | `/manuais/api/anotacoes` | O próprio | Lê, grava as diferenças (`novas`, `mudadas`, `apagadas`) e apaga as de um documento |
| GET | `/manuais/api/favoritos/exportar` e `/anotacoes/exportar` | O próprio | Arquivo JSON |
| POST | `/manuais/api/favoritos/importar` e `/anotacoes/importar` | O próprio | Arquivo de até 20 MB |
| GET | `/manuais/api/andamento` | Todos | Documentos que a busca já lê; `null` quando lê todos |
| GET | `/manuais/edicoes/{id}/manual/{pasta}` e `/edicoes/{id}/doc/{caminho}` | Todos | Edição antiga guardada, só para consulta. O PDF e `/api/destino` aceitam `?edicao={id}` |
| GET | `/manuais/atualizar` e `/atualizar/relatorio` | Enc., Insp. e Adm. | Tela de atualização; relatório da última leitura |
| GET | `/manuais/api/atualizacao` | Enc., Insp. e Adm. | Operação em curso |
| GET | `/manuais/api/falhas` | Todos | Procedimentos do FIM de uma mensagem (`q`) ou de um capítulo (`ata`), para a tela da pane |
| GET | `/manuais/api/publicacoes` | Todos | Manuais que têm o capítulo `ata`, com link para ele, para a pane no celular |
| POST | `/manuais/api/atualizacao/comparar` | Enc., Insp. e Adm. | O que a pasta escolhida mudaria. Não grava |
| POST | `/manuais/api/atualizacao` | Enc., Insp. e Adm. | Abre o envio dos manuais escolhidos |
| POST | `/manuais/api/atualizacao/{id}/partes` | Enc., Insp. e Adm. | Pedaços de arquivos, até 16 MB por pedido. Repetir é seguro |
| POST | `/manuais/api/atualizacao/{id}/concluir` e `/cancelar` | Enc., Insp. e Adm. | Encerra o envio e troca, ou desiste |
| POST | `/manuais/api/acervo/verificar`, `/copiar`, `/retirar` e `/voltar` | Enc., Insp. e Adm. | Relê o acervo, copia para o R2, retira um manual ou volta a uma revisão. 409 se houver outra operação |
| DELETE | `/manuais/api/guardados` | Enc., Insp. e Adm. | Apaga uma revisão guardada (`guardado`, `pasta`) |

Com o índice danificado, `/manuais` responde 503 e diz como refazê-lo.

### Publicações avulsas

Base: `/publicacoes`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/publicacoes/api/avulsas` | Todos | Busca de publicações avulsas por metadados |
| GET | `/publicacoes/api/avulsas/{avulsa_id}` | Todos | Detalhe de uma publicação avulsa |
| POST | `/publicacoes/api/avulsas` | Enc, Insp, Adm | Cadastrar publicação avulsa |
| PATCH | `/publicacoes/api/avulsas/{avulsa_id}` | Enc, Insp, Adm | Corrigir metadados ou transicionar vigência |
| DELETE | `/publicacoes/api/avulsas/{avulsa_id}` | Adm | Excluir publicação avulsa (soft delete) |
| POST | `/publicacoes/api/avulsas/{avulsa_id}/anexos` | Enc, Insp, Adm | Upload de anexo (PDF/imagem escaneada) |
| GET | `/publicacoes/avulsas/{avulsa_id}/anexo/{anexo_id}` | Todos | Entrega o anexo de uma publicação avulsa |

- Anexo de avulsa: 10/min, até `PUBLICACOES_AVULSAS_MAX_UPLOAD_MB`.
- `aplicabilidade` vazia significa frota inteira. Na edição, só muda o campo enviado.
- `/publicacoes`, `/publicacoes/viewer/...`, `/publicacoes/manuais/...` e `/m/publicacoes` redirecionam para `/manuais`.

## 12. Pedidos

Base: `/pedidos`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/pedidos/` | Todos | Listar pedidos |
| GET | `/pedidos/resumo` | Todos | Contadores de resumo (cards) |
| GET | `/pedidos/export` | Todos | Exportar relatório de pedidos (CSV/XLSX) |
| POST | `/pedidos/` | Enc, Insp, Adm | Criar novo pedido |
| GET | `/pedidos/{pedido_id}` | Todos | Detalhar pedido |
| PUT | `/pedidos/{pedido_id}` | Enc, Insp, Adm | Editar pedido (somente PENDENTE) |
| POST | `/pedidos/{pedido_id}/atender` | Enc, Insp, Adm | Marcar pedido como ATENDIDO |
| POST | `/pedidos/{pedido_id}/cancelar` | Enc, Insp, Adm | Marcar pedido como CANCELADO |
| DELETE | `/pedidos/{pedido_id}` | Enc, Insp, Adm | Soft delete de pedido |
| POST | `/pedidos/{pedido_id}/restaurar` | Enc, Insp, Adm | Restaurar pedido excluído |

- `numero_pedido` é digitado pelo usuário e único; repetição devolve 409.
- **Oficina:** P/N do cadastro define a do pedido, e `oficina` só vale para os demais. P/N de oficina em que a pessoa não atua dá `403`. Pedido sem oficina aparece para todas, com o seletor em qualquer posição.
- `EMERGENCIA` exige `numero_emergencia`. Cancelar exige motivo. Só pedidos `PENDENTE` podem ser editados, atendidos ou cancelados.
- Aeronave inativa é aceita; a tela avisa.
- A lista devolve o total no cabeçalho `X-Total-Count`. Exportação limitada a 10/min.

## 13. Encarregado (ciência de alterações)

Base: `/api/v1/encarregado`

| Método | Rota | Permissão | Descrição |
|---|---|---|---|
| GET | `/api/v1/encarregado/pendentes` | Todos | Listar alterações pendentes de ciência, agrupadas por categoria |
| POST | `/api/v1/encarregado/ciencia` | Enc, Adm | Registrar ciência de um item (idempotente) |
| POST | `/api/v1/encarregado/ciencia/lote` | Enc, Adm | Registrar ciência de todos os itens pendentes de uma categoria |
| POST | `/api/v1/encarregado/ciencia/lote/desfazer` | Enc, Adm | Desfazer um lote de ciências |
| DELETE | `/api/v1/encarregado/ciencia/{ciencia_id}` | Enc, Adm | Desfazer uma ciência já registrada |

- `/pendentes` traz até 100 itens por categoria e o total real de cada uma. Não há prazo.
- **Opcionais na ciência:** `observacao` (até 500 caracteres) e `motivo`, este só no inventário. No lote, vão em `anotacoes`, uma por alteração escrita. `409` se a alteração já tinha ciência e o texto se perderia.
- **Troca:** é um item só, o da peça que entrou. A ciência grava também a da que saiu; `ids` traz as duas, para desfazer.
- **Oficina:** da pane, a que resolveu; da tarefa, a dela; do inventário e dos vencimentos, a do P/N. A tela consulta uma por vez, com `?oficina=`.
- O lote vale para uma oficina: `oficina` é obrigatória para quem atua em mais de uma. Desfazer ignora as ciências de oficina em que a pessoa não atua.
- O lote recebe em `ate` o `consultado_em` de `/pendentes`: o que foi registrado depois continua pendente.
- A ciência vale para todos os usuários e pode ser desfeita.

## 14. Páginas HTML

Todas exigem sessão, exceto `/login`, `/sw.js` e `/`, que redireciona para `/dashboard`. `/configuracoes` é exclusiva do administrador.

**Desktop:** `/`, `/dashboard`, `/login`, `/sw.js`, `/panes`, `/panes/{pane_id}/detalhes`, `/frota`, `/efetivo`, `/inventario`, `/inspecoes`, `/inspecoes/{id}/detalhes`, `/vencimentos`, `/pedidos`, `/encarregado`, `/calendario`, `/publicacoes/avulsas`, `/configuracoes`. As de manuais estão na seção 11.

**Mobile:** `/m/`, `/m/aeronave/{aeronave_id}`, `/m/pane/nova`, `/m/pane/{pane_id}`, `/m/inspecao/{inspecao_id}`

**Endereços antigos**, que redirecionam para `/manuais`: `/publicacoes`, `/publicacoes/viewer/...`, `/publicacoes/manuais/...` e `/m/publicacoes`.

## 15. Enums

| Enum | Valores |
|---|---|
| `StatusAeronave` | `DISPONIVEL`, `INDISPONIVEL`, `INSPEÇÃO`, `ESTOCADA`, `INATIVA` (`OPERACIONAL` é legado) |
| `StatusPane` | `ABERTA`, `RESOLVIDA` |
| `TipoAnexo` | `IMAGEM`, `DOCUMENTO` |
| `StatusItem` | `ATIVO`, `ESTOQUE`, `REMOVIDO` |
| `StatusVencimento` | `OK`, `VENCENDO`, `VENCIDO`, `PRORROGADO` |
| `OrigemControle` | `PADRAO`, `ESPECIFICO` |
| `StatusInspecao` | `ABERTA`, `EM_ANDAMENTO`, `CONCLUIDA`, `CANCELADA` |
| `StatusTarefaInspecao` | `PENDENTE`, `CONCLUIDA`, `N/A` |
| `StatusPedido` / `TipoPedido` | `PENDENTE`, `ATENDIDO`, `CANCELADO` / `NORMAL`, `EMERGENCIA` |
| `TipoPublicacao` | `BO`, `BS`, `NPO`, `BT`, `OUTRO` |
| `StatusPublicacaoAvulsa` | `VIGENTE`, `CANCELADO`, `SUBSTITUIDO` |
| `EntidadeAuditada` / `AcaoAuditoria` | `MODELO_EQUIPAMENTO`, `SLOT`, `ITEM` / `CREATE`, `UPDATE`, `DELETE` |
| `CategoriaCiencia` | `PANES`, `INSPECAO`, `INVENTARIO`, `VENCIMENTOS` |
| `EventoCiencia` | `CONCLUSAO`, `EXECUCAO`, `INSTALACAO`, `REMOCAO`, `PRORROGACAO` |
