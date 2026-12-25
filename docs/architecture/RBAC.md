# Controle de Acesso por Perfil (RBAC) — SAA29

> **Sincronizado com o código em 24/12/2026.** A matriz mostra o que a API realmente permite.
> A permissão de cada rota está em [`referencia-api.md`](referencia-api.md).

## 1. Perfis

Os nomes canônicos ficam em `app/modules/auth/roles.py`. O enum `TipoPapel` (`app/shared/core/enums.py`) repete os mesmos valores.

| Perfil | Papel na manutenção |
|---|---|
| **MANTENEDOR** | Executa: registra panes, dá baixa em serviços, instala e remove equipamentos |
| **ENCARREGADO** | Coordena: distribui tarefas, controla a frota e acompanha as alterações |
| **INSPETOR** | Fiscaliza: gerencia inspeções, prorrogações, pedidos e publicações |
| **ADMINISTRADOR** | Administra o sistema e possui todas as permissões. Não deve ser usado na operação diária |

### 1.1 Oficinas

O perfil diz o que a pessoa pode fazer; a oficina diz em quais registros ([ADR-007](adr/007-oficinas.md)). A matriz abaixo vale dentro da oficina em que o militar atua.

| Cadastro | O que permite |
|---|---|
| **Atua em** | Ver e trabalhar nos registros da oficina, conforme o perfil |
| **Só consulta** | Ver a janela liberada de outra oficina (Panes, Inspeções, Inventário, Vencimentos, Pedidos ou Ciência), sem alterar |
| Nada marcado | O registro responde `404`, como se não existisse |

- Toda conta nova começa só com a própria oficina. Só o Administrador altera, e ele atua em todas as ativas.
- São de todos: Frota, Efetivo, férias, serviços e previsões do Calendário, manuais e publicações avulsas.

## 2. Matriz de permissões

### Geral e efetivo

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Entrar, sair e trocar a própria senha ² | ✅ | ✅ | ✅ | ✅ |
| Consultar efetivo e indisponibilidades (lançadas no Calendário) | ✅ | ✅ | ✅ | ✅ |
| Criar, editar, desativar e reativar usuários; redefinir senha | ❌ | ❌ | ❌ | ✅ |
| Abrir a página Configurações | ❌ | ❌ | ❌ | ✅ |

### Panes

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Consultar, registrar, concluir, anexar arquivos e exportar | ✅ | ✅ | ✅ | ✅ |
| Assumir ou atribuir a outro militar ativo, ao criar e depois | ✅ | ✅ | ✅ | ✅ |
| Editar descrição e sistema ATA | ❌ | ✅ | ✅ | ✅ |
| Remover anexo, excluir e restaurar pane | ❌ | ✅ | ❌ | ✅ |

### Aeronaves

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Consultar a frota e as horas de voo | ✅ | ✅ | ✅ | ✅ |
| Lançar horas de voo | ❌ | ✅ | ❌ | ✅ |
| Mudar a situação da aeronave, inclusive ativar e inativar | ❌ | ✅ | ❌ | ✅ |
| Cadastrar e editar aeronave | ❌ | ❌ | ❌ | ✅ |

### Equipamentos e inventário

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Consultar inventário, PNs, slots, itens e histórico; exportar | ✅ | ✅ | ✅ | ✅ |
| Conferir o inventário com a planilha do SILOMS (não grava nada) | ✅ | ✅ | ✅ | ✅ |
| Instalar e remover equipamento | ✅ | ✅ | ❌ | ✅ |
| Ajustar número de série no inventário | ✅ | ✅ | ❌ | ✅ |
| Transferir equipamento instalado em outra aeronave | ✅ | ✅ | ❌ | ✅ |
| Importar planilha XLSX | ❌ | ✅ | ❌ | ✅ |
| Cadastrar e alterar PNs, slots e itens; ver auditoria | ❌ | ❌ | ❌ | ✅ |

### Vencimentos

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Consultar matriz e histórico | ✅ | ✅ | ✅ | ✅ |
| Registrar execução | ✅ | ✅ | ❌ | ✅ |
| Prorrogar ou cancelar prorrogação | ❌ | ✅ | ✅ | ✅ |
| Gerenciar tipos de controle e periodicidades | ❌ | ❌ | ❌ | ✅ |

A prorrogação exige o número do documento. A execução com data anterior à última exige o motivo.

### Inspeções

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Consultar, emitir PDFs e exportar | ✅ | ✅ | ✅ | ✅ |
| Executar tarefa do checklist, inclusive em nome de outro militar | ✅ | ✅ | ✅ | ✅ |
| Adicionar tarefa avulsa | ✅ | ✅ | ✅ | ✅ |
| Abrir, editar e finalizar a inspeção; incluir outra oficina | ❌ | ✅ | ✅ | ✅ |
| Cancelar a inspeção ³ | ❌ | ✅ | ✅ | ✅ |
| Gerenciar tipos, modelos e catálogo de tarefas ¹ | ❌ | ✅ | ❌ | ✅ |

A tarefa avulsa é liberada a todos por ser requisito de segurança de voo.

Cada tarefa tem oficina: só altera quem atua nela, e cada oficina finaliza a sua parte.

³ Inspeção de duas oficinas só é cancelada por quem atua nas duas, ou pelo Administrador.

### Calendário

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Consultar; criar, editar e excluir eventos próprios | ✅ | ✅ | ✅ | ✅ |
| Editar e excluir evento de terceiros e ver detalhes de evento privado | ❌ | ✅ | ❌ | ✅ |
| Gerenciar tipos de evento | ❌ | ❌ | ❌ | ✅ |

### Publicações

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Manuais (`/manuais`): consultar, buscar, abrir, imprimir e baixar | ✅ | ✅ | ✅ | ✅ |
| Manuais: favoritar, anotar e ver o próprio histórico | ✅ | ✅ | ✅ | ✅ |
| Manuais: atualizar, voltar a uma revisão, retirar e verificar o acervo | ❌ | ✅ | ✅ | ✅ |
| Cadastrar e editar publicação avulsa e seus anexos | ❌ | ✅ | ✅ | ✅ |
| Excluir publicação avulsa | ❌ | ❌ | ❌ | ✅ |

Em `/manuais`, favoritos, histórico e anotações são de cada militar: ninguém vê nem altera os de outro, nem o Administrador pela tela. A consulta não é registrada, por decisão do responsável; o histórico guarda só a última leitura de cada documento, e o próprio militar pode limpá-lo.

### Pedidos e ciência do encarregado

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Consultar pedidos, resumo e exportar | ✅ | ✅ | ✅ | ✅ |
| Criar, editar, atender e cancelar pedidos | ❌ | ✅ | ✅ | ✅ |
| Ver alterações pendentes de ciência | ✅ | ✅ | ✅ | ✅ |
| Registrar ou desfazer ciência | ❌ | ✅ | ❌ | ✅ |

Pedido e ciência seguem a oficina do registro. O "Dar ciência em todos" vale para uma oficina por vez.

² Entrar, renovar a sessão e sair não exigem sessão válida.

¹ A tela fica em `/configuracoes`, que só abre para o Administrador; ao Encarregado resta a API. Decisões sobre permissões em [`LC-108`](../backlog/resolvidos/core_infra/LC-108_permissoes_por_perfil.md).

## 3. Implementação

### 3.1 API

O backend é a fonte de verdade. As dependências ficam em `app/bootstrap/dependencies.py`:

| Dependência | Quem passa |
|---|---|
| `CurrentUser` | Qualquer usuário autenticado |
| `ExecucaoPermitida` | Mantenedor, Encarregado e Administrador |
| `EncarregadoOuAdmin` | Encarregado e Administrador |
| `InspetorOuAdmin` | Inspetor e Administrador |
| `EncarregadoInspetorOuAdmin` | Encarregado, Inspetor e Administrador |
| `AdminRequired` | Administrador |
| `ensure_role(...)` | Os perfis informados, em regra que depende do registro |
| `EscopoAtual` | Não barra ninguém: entrega as oficinas da pessoa. Obrigatória em rota com registro de oficina |

```python
@router.post("/")
async def criar_equipamento(dados: schemas.ModeloEquipamentoCreate, db: DBSession, current_user: AdminRequired):
    ...
```

Regras que dependem do registro, como "só o dono edita o evento", ficam no corpo da rota ou no service.

### 3.2 Páginas

As rotas de `app/web/pages/` exigem sessão antes de renderizar. Só `/configuracoes` exige um perfil específico, o Administrador; `/efetivo` abre para qualquer usuário autenticado e esconde as ações administrativas.

### 3.3 Interface

- O atributo `data-role` esconde elementos por perfil, aplicado por `auth_check.js`. Aceita vários perfis separados por vírgula.
- Os dados do usuário vêm de `GET /auth/me`, e não do que está gravado no navegador.
- Esconder um botão **não** é controle de acesso: toda ação precisa da dependência na rota.
- Eventos são ligados com `addEventListener` em arquivo `.js` externo, conforme [`CSP.md`](../methodology/CSP.md).

## 4. Rastreabilidade

| Ação | Onde fica registrada |
|---|---|
| Criação e conclusão de pane | `panes.criado_por_id`, `panes.concluido_por_id` |
| Alteração de PN, slot e item | `auditoria_dados_mestres`, com antes e depois |
| Execução de vencimento | `execucoes_vencimento_historico` |
| Prorrogação | `prorrogacoes_vencimento.registrado_por_id` |
| Abertura, conclusão e cancelamento de inspeção | `inspecoes.aberto_por_id`, `concluido_por_id` e `cancelado_por_id`, com as datas |
| Finalização por oficina | `inspecao_oficinas.finalizada_por_id` e `finalizada_em` |
| Execução de tarefa de inspeção | `inspecao_tarefas.executado_por_id` (quem executou) e `lancado_por_id` (quem registrou) |
| Exclusão e restauração de pedido | `pedidos.excluido_por_id` e `restaurado_por_id`, com as datas |
| Ciência de alteração | `encarregado_ciencias.usuario_id` |
| Instalação e remoção | `instalacoes.usuario_id` (quem instalou) e `instalacoes.removido_por_id` (quem removeu) |

## 5. Diretrizes

1. O backend decide; a interface só facilita.
2. Novos perfis são criados apenas em `roles.py`.
3. Toda ação crítica grava autor e data.
4. Mudou uma permissão no código? Atualize esta matriz e a referência da API na mesma PR.
