# Controle de Acesso por Perfil (RBAC) — SAA29

> **Sincronizado com o código em 22/12/2026.** A matriz mostra o que a API realmente permite.
> A permissão de cada rota está em [`referencia-api.md`](referencia-api.md).

## 1. Perfis

Os nomes canônicos ficam em `app/modules/auth/roles.py`. O enum `TipoPapel` (`app/shared/core/enums.py`) repete os mesmos valores.

| Perfil | Papel na manutenção |
|---|---|
| **MANTENEDOR** | Executa: registra panes, dá baixa em serviços, instala e remove equipamentos |
| **ENCARREGADO** | Coordena: distribui tarefas, controla a frota e acompanha as alterações |
| **INSPETOR** | Fiscaliza: gerencia inspeções, prorrogações, pedidos e publicações |
| **ADMINISTRADOR** | Administra o sistema e possui todas as permissões. Não deve ser usado na operação diária |

## 2. Matriz de permissões

### Geral e efetivo

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Entrar, sair e trocar a própria senha | ✅ | ✅ | ✅ | ✅ |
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
| Consultar a frota | ✅ | ✅ | ✅ | ✅ |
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
| Abrir, editar, concluir e cancelar inspeção | ❌ | ✅ | ✅ | ✅ |
| Gerenciar tipos, modelos e catálogo de tarefas ¹ | ❌ | ✅ | ❌ | ✅ |

A tarefa avulsa é liberada a todos por ser requisito de segurança de voo.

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
| Módulo anterior: consultar, buscar, abrir documentos e marcar favoritos | ✅ | ✅ | ✅ | ✅ |
| Cadastrar e editar publicação avulsa e seus anexos | ❌ | ✅ | ✅ | ✅ |
| Enviar edição do acervo | ❌ | ❌ | ✅ | ✅ |
| Ativar, arquivar e excluir edição; excluir avulsa | ❌ | ❌ | ❌ | ✅ |

O envio de edição fica em `/configuracoes`, que só abre para o Administrador; ao Inspetor, na prática, resta a API.

Em `/manuais`, favoritos, histórico e anotações são de cada militar: ninguém vê nem altera os de outro, nem o Administrador pela tela. A consulta não é registrada, por decisão do responsável; o histórico guarda só a última leitura de cada documento, e o próprio militar pode limpá-lo. O registro de aberturas vale só para o módulo anterior.

### Pedidos e ciência do encarregado

| Função | Man | Enc | Insp | Adm |
|---|:--:|:--:|:--:|:--:|
| Consultar pedidos, resumo e exportar | ✅ | ✅ | ✅ | ✅ |
| Criar, editar, atender e cancelar pedidos | ❌ | ✅ | ✅ | ✅ |
| Ver alterações pendentes de ciência | ✅ | ✅ | ✅ | ✅ |
| Registrar ou desfazer ciência | ❌ | ✅ | ❌ | ✅ |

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
| Execução de tarefa de inspeção | `inspecao_tarefas.executado_por_id` (quem executou) e `lancado_por_id` (quem registrou) |
| Instalação e remoção | `instalacoes.usuario_id` (quem instalou) e `instalacoes.removido_por_id` (quem removeu) |
| Abertura de documento técnico | `publicacoes_acessos` |

## 5. Diretrizes

1. O backend decide; a interface só facilita.
2. Novos perfis são criados apenas em `roles.py`.
3. Toda ação crítica grava autor e data.
4. Mudou uma permissão no código? Atualize esta matriz e a referência da API na mesma PR.
