# Roadmap das correções (LC-01 a LC-125)

> **Criado em:** 22/12/2026 · **Problemas descritos em:** [`achados_leitura_completa_2026-12.md`](../achados_leitura_completa_2026-12.md)
> **Situação e próximo passo:** [`NEXT_CORRECOES.md`](NEXT_CORRECOES.md)

Correções organizadas **por módulo**, dos mais essenciais aos menos. Uma etapa só começa depois que a anterior foi validada pelo responsável. O sistema continua em **Python**.

## 1. Etapas

| Etapa | Módulo | Achados | Branch | Situação |
|:-:|---|:-:|---|---|
| 0 | Preparação | 4 | `fix/etapa-00-preparacao` | **Concluída** em 22/12/2026 |
| 1 | Core e pontos que atravessam o sistema | 16 | `fix/etapa-01-core` | **Concluída** em 22/12/2026 |
| 2 | Autenticação e usuários | 7 | `fix/etapa-02-auth` | **Concluída** em 22/12/2026 |
| 3 | Aeronaves | 4 | `fix/etapa-03-aeronaves` | **Concluída** em 22/12/2026 |
| 4 | Equipamentos e inventário | 12 | `fix/etapa-04-equipamentos` | **Concluída** em 22/12/2026 |
| 5 | Vencimentos | 10 | `fix/etapa-05-vencimentos` | **Concluída** em 22/12/2026 |
| 6 | Panes | 9 | `fix/etapa-06-panes` | **Concluída** em 22/12/2026 |
| 7 | Inspeções | 9 | `fix/etapa-07-inspecoes` | **Concluída** em 23/12/2026 |
| 8 | Encarregado e Pedidos | 5 | `fix/etapa-08-encarregado-pedidos` | **Concluída** em 23/12/2026 |
| 9 | Calendário | 4 | `fix/etapa-09-calendario` | **Concluída** em 23/12/2026 |
| 10 | Publicações | 19 | `feature/etapa-10-manuais-a29` | **Concluída** em 23/12/2026 |
| 11 | Limpeza final | 6 | `fix/etapa-11-limpeza` | **Concluída** em 24/12/2026 |
| 12 | Hospedagem | 4 | `feature/oficinas-bet-bei` | Código pronto em 24/12/2026. Falta validar no servidor |
| 13 | Mobile | 5 | `fix/etapa-13-mobile` | Adiada até resolver as pendências críticas |

São 112 achados nas etapas. O **LC-108** (permissões por perfil) foi decidido em partes, nas etapas 3, 4 e 7.

**Por que esta ordem:** Aeronaves e Usuários são a base de quase todas as tabelas. Equipamentos depende dos dois e sustenta Vencimentos. Inspeções usa Panes, Equipamentos e Vencimentos. Calendário e Publicações são os menos essenciais.

## 2. Como cada etapa funciona

1. **Branch nova** a partir da `development`, com o nome da tabela acima.
2. **Decisões** da etapa respondidas pelo responsável antes de mexer no código.
3. **Uma correção por vez.** Para cada achado:
   1. reproduzir o problema, com teste que falhe sempre que possível;
   2. corrigir e rodar os testes;
   3. criar o arquivo do achado em `docs/backlog/resolvidos/<pasta do módulo>/`;
   4. atualizar o achado em `achados_leitura_completa_2026-12.md`;
   5. marcar a linha neste roadmap e fazer um commit próprio.
4. **Fechamento técnico:** suíte completa, `ruff`, conferência da CSP e documentos do módulo atualizados.
5. **Validação do responsável**, com o roteiro "Como validar" da etapa.
6. **Merge na `development`** só depois da validação. O merge na `main` é outro passo e exige confirmação do backup manual do banco ([`merge_main.md`](../../methodology/merge_main.md)).

**Regras fixas:** respeitar `docs/methodology`, sobretudo a [CSP](../../methodology/CSP.md); testar gravações em cópia do banco, nunca no banco real; problema novo encontrado no caminho vira achado novo (LC-112 em diante), sem ampliar a etapa em silêncio.

### 2.1 Arquivo de cada achado

Nome: `LC-XX_assunto_curto.md`. Conteúdo:

```markdown
# LC-XX · Título do achado

> **Etapa:** N · **Resolvido em:** DD/MM/AAAA · **Branch:** `fix/etapa-NN-nome`

## Problema
O que acontecia, onde e qual o impacto.

## Solução
O que mudou, por que essa opção e quais arquivos foram alterados.

## Verificação
Testes criados e o que foi conferido na tela.
```

Se a decisão for não corrigir, o arquivo registra o motivo em "Solução".

### 2.2 Situação de cada achado

`[ ]` pendente · `[~]` em andamento · `[x]` resolvido · `[-]` mantido por decisão

## 3. Detalhe das etapas

### Etapa 0 · Preparação

**Objetivo:** Tirar do repositório o que expõe credenciais ou pode apagar dados por engano.  
**Registro em:** `resolvidos/core_infra/`

> A Conferência com SILOMS, já na `development` em commit próprio, é validada junto com esta etapa.

**Decisões do responsável:**

- Trocar as chaves do R2 só na etapa 11, porque o projeto ainda não guarda dado sensível. *(decidido em 22/12/2026)*
- Mover os dois scripts para `docs/legacy/`, em vez de apagar. *(decidido em 22/12/2026)*
- Manter o histórico do Git por enquanto, por segurança, e limpá-lo só antes do lançamento final. *(decidido em 22/12/2026)*

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-106 | Mascarar os valores nos cinco documentos. A troca das credenciais foi levada para a etapa 11 |
| `[x]` | LC-08 | Retirar do versionamento o backup do banco e os dois arquivos `var/db.r2tmp-*`, mantendo as cópias locais |
| `[x]` | LC-07 | Mover `scripts/test_seed_refactor.py` para `docs/legacy/scripts/`, com trava |
| `[x]` | LC-99 | Mover `scripts/maintenance/cleanup_production.py` para `docs/legacy/scripts/`, com trava |

**Como validar:**

- Entrar no sistema e abrir as telas principais.
- Testar a janela da **Conferência com SILOMS** com uma planilha simulada. O teste com planilha real ficou para depois (seção 5).

### Etapa 1 · Core e pontos que atravessam o sistema

**Objetivo:** Firmar a base e criar o padrão único que os módulos seguintes vão usar.  
**Registro em:** `resolvidos/core_infra/`

> O LC-93 terminou na etapa 9. O LC-94 terminou na etapa 10.2.

**Decisões do responsável:**

- LC-12: `/docs` **desativado**.
- LC-97: Service Worker **só nas telas `/m/`**. A versão mobile é um esboço e fica para a etapa 13.
- LC-24: **trocar** `python-jose` por `PyJWT`, já que não exigiu refatoração.

Respondidas em 22/12/2026.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-20 | Ligar as chaves estrangeiras nos testes. **É o primeiro item**, porque pode revelar outros erros |
| `[x]` | LC-93 | Criar uma função única de data e hora local no servidor e outra no navegador. Cada módulo passa a usá-la na sua etapa |
| `[x]` | LC-94 | Criar busca que ignore acento e maiúsculas no SQLite. Cada módulo a adota na sua etapa |
| `[x]` | LC-14 | Padronizar a proteção de texto na tela (`escapeHtml` ou `textContent`). Cada tela é corrigida na etapa do seu módulo |
| `[x]` | LC-11 | Enviar a CSP também nas respostas de erro geradas por middlewares |
| `[x]` | LC-12 | Tratar a tela `/docs`, sem afrouxar a CSP |
| `[x]` | LC-13 | Verificar no navegador se a fonte é bloqueada; se for, servi-la localmente |
| `[x]` | LC-15 | Levar para `/login` quem abre os detalhes de pane ou inspeção sem sessão |
| `[x]` | LC-16 | Alinhar o `.env.example` aos padrões reais e retirar o PostgreSQL |
| `[x]` | LC-21 | Informar a versão correta na API, a partir de um só lugar |
| `[x]` | LC-22 | Usar o mesmo banco padrão em `run_app.py` e na aplicação |
| `[x]` | LC-23 | Remover de `shared` a dependência de módulos e trocar `print` por log |
| `[x]` | LC-24 | Avaliar a troca do `python-jose` e retirar o `asyncpg` |
| `[x]` | LC-25 | Garantir o commit antes das tarefas de fundo e fixar a versão do FastAPI até lá |
| `[x]` | LC-96 | Atualizar o cache do celular a cada versão, sem depender de alteração manual |
| `[x]` | LC-97 | Limitar o alcance do Service Worker |

**Como validar:**

- Entrar, sair e navegar por todas as telas.
- Anexar uma foto a uma pane e abri-la em seguida.
- Sair e abrir o endereço de detalhes de uma pane: deve aparecer a tela de login.

### Etapa 2 · Autenticação e usuários

**Objetivo:** Sessão estável e bloqueio de conta correto.  
**Registro em:** `resolvidos/modulo_auth/`

**Decisões do responsável:**

- LC-110: férias, serviço e consultas são lançados **só no Calendário**, e a tela Efetivo mostra quem está indisponível hoje. Respondida em 22/12/2026.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-27 | Permitir sair com a sessão vencida, apagando os cookies e revogando a renovação |
| `[x]` | LC-28 | Evitar que duas abas renovando juntas derrubem as sessões do usuário |
| `[x]` | LC-29 | Renovar a sessão também ao navegar entre páginas |
| `[x]` | LC-30 | Zerar o contador ao fim do bloqueio e não revelar se a conta existe |
| `[x]` | LC-31 | Invalidar o acesso atual ao trocar a senha; limitar `observacao` e exigir trigrama de 3 letras |
| `[x]` | LC-100 | Fazer o `reset_admin.py` pedir a conta, limpar o bloqueio e revogar as sessões |
| `[x]` | LC-110 | Aplicar a decisão sobre as indisponibilidades |

**Como validar:**

- Lançar férias para um militar no Calendário e conferir a caixa "Efetivo hoje" no Dashboard e a coluna "Situação hoje" na tela Efetivo.
- Redefinir a senha de um usuário: a sessão aberta dele deve cair.
- Abrir uma página sem sessão e entrar: o sistema deve voltar a ela.
- Usar duas abas por mais de 15 minutos. Exige `JWT_EXPIRE_MINUTES=15` no `.env`.

O bloqueio por senha errada fica desligado em `APP_ENV=development` e é conferido por teste automático.

### Etapa 3 · Aeronaves

**Objetivo:** Cadastro e situação da frota confiáveis.  
**Registro em:** `resolvidos/modulo_aeronaves/`

**Decisões do responsável:**

- LC-03: **opcional e fora do formulário.** A data é irrelevante para o uso prático.
- LC-35: **a situação pode ser escolhida à mão, mesmo com pane aberta.** Em inspeção, não: só encerrando a inspeção ou inativando a aeronave.
- LC-108, parte 1: **não.** O Inspetor não ativa nem inativa aeronave, para evitar mudança acidental.
- LC-35: **o Encarregado também muda a situação**, inclusive para inativar e reativar.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-03 | Fazer o cadastro de aeronave pela tela funcionar |
| `[x]` | LC-33 | Permitir editar aeronave ESTOCADA ou INATIVA |
| `[x]` | LC-35 | Recalcular a situação ao reativar e respeitar a RN-15 na edição |
| `[x]` | LC-41 | Informar o campo que falta, em vez de "já cadastrados" |

**Como validar:**

- Em Configurações, cadastrar uma aeronave de teste. Em Frota, editar o número de série dela.
- Em Configurações, "Alterar Status": estocar, inativar e reativar a aeronave de teste.
- Em Frota, mudar para `DISPONIVEL` uma aeronave com pane aberta e conferir no Dashboard. Abrir outra pane nela: volta a `INDISPONIVEL`.
- Em Frota, editar uma aeronave em inspeção: a única mudança liberada é `INATIVA`.
- Entrar como Encarregado e mudar uma situação em Frota: matrícula e número de série ficam travados.

### Etapa 4 · Equipamentos e inventário

**Objetivo:** Rastreabilidade correta e carga inicial segura a partir do SILOMS.  
**Registro em:** `resolvidos/modulo_inventario/`

> A coluna "SILOMS" do PDF da Ordem de Inspeção mostra o número do SAA29. O nome será corrigido na etapa 7.

**Decisões do responsável:**

- LC-04: **a posição fora da planilha não é alterada.**
- **P/N que só muda depois do último "-" é aceito como equivalente,** sem coluna nova e sem pergunta ao usuário. O risco de duas peças com o mesmo S/N foi considerado mínimo.
- LC-108, parte 2: **sim, o Mantenedor ajusta número de série** e também transfere item de outra aeronave, com confirmação. A posição de origem fica desinstalada.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-04 | Não gravar número de série inventado e mostrar o que não foi importado |
| `[x]` | LC-43 | Preservar quem instalou e registrar quem removeu |
| `[x]` | LC-44 | Recusar remoção anterior à instalação ou repetida |
| `[x]` | LC-46 | Conferir P/N compatível e slot ativo; dar mensagem própria a cada erro |
| `[x]` | LC-45 | Respeitar a ordem de exibição na tela do inventário |
| `[x]` | LC-47 | Contar só slots ativos |
| `[x]` | LC-48 | Mostrar o P/N na configuração desde a primeira abertura |
| `[x]` | LC-49 | Proteção proposital: manter a regra e só explicar o motivo na tela |
| `[x]` | LC-50 | Recusar texto vazio, permitir limpar campos opcionais e limitar o histórico |
| `[x]` | LC-51 | Descartar resposta atrasada no filtro e mostrar a causa do erro de remoção |
| `[x]` | LC-52 | Corrigir comentários desatualizados no código |
| `[x]` | LC-102 | Corrigir ou remover os três scripts de sincronização de slots |

**Como validar:**

- Como Mantenedor, em Inventário: trocar um número de série e remover um item. Sem aeronave escolhida, a tela mostra o histórico: confira o trigrama e a hora.
- Ainda como Mantenedor, digitar o S/N de um item instalado em outra aeronave: o sistema pede confirmação e transfere. Na aeronave que cedeu, a posição aparece como DESINSTALADO.
- Em Configurações, Gerenciar Slots: definir a ordem de uma posição e conferir no Inventário.
- Fazer uma carga inicial em **cópia** do banco e conferir com o SILOMS, de preferência com planilha real (seção 5).

### Etapa 5 · Vencimentos

**Objetivo:** O mesmo status de vencimento em todas as telas e PDFs.  
**Registro em:** `resolvidos/modulo_vencimentos/`

**Decisões do responsável:**

- **A segunda prorrogação soma ao prazo já estendido.**
- **Aeronave só com itens prorrogados aparece como OK,** com aviso faltando 7 dias para o fim da prorrogação.
- **Mudança de periodicidade não será tratada:** o ciclo definido não costuma mudar.
- LC-111: **todos que registram execução** podem confirmar uma data retroativa, informando o motivo.
- LC-112: **mostrar os vencimentos no Calendário,** para aparecerem no Dashboard.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-02 | Calcular o status pela data no painel e nos dois PDFs, sem depender da coluna gravada |
| `[x]` | LC-107 | Usar um só nome para posição sem equipamento na API e na tela |
| `[x]` | LC-53 | Tirar da matriz os slots inativados |
| `[x]` | LC-54 | Não misturar P/Ns com o mesmo nome genérico |
| `[x]` | LC-55 | Recusar prorrogação com zero ou menos dias |
| `[x]` | LC-57 | Corrigir o P/N do MDP na carga de regras |
| `[x]` | LC-58 | Considerar a prorrogação na consulta por item e limpar espaços do nome. O bloqueio de exclusão da regra é proposital e fica |
| `[x]` | LC-59 | Declarar o formato de resposta da matriz |
| `[x]` | LC-111 | Aceitar execução com data retroativa, como a de fabricação da bateria, com confirmação e motivo obrigatório |
| `[x]` | LC-112 | Mostrar os vencimentos no Calendário e no Dashboard |

**Como validar:**

- Comparar os números da tela Vencimentos com os do Dashboard, e um item vencido com a Ordem de Inspeção impressa.
- Como Encarregado ou Inspetor, prorrogar um item por 30 dias duas vezes: a segunda soma à primeira. Cancelar: volta a valer a primeira.
- No Dashboard, avançar as semanas e conferir os vencimentos no Calendário. O clique abre a aeronave em Vencimentos.
- No TLV de um ELT já executado hoje, lançar 31/08/2024: o sistema pede confirmação e motivo, e o vencimento passa a 31/08/2029.

### Etapa 6 · Panes

**Objetivo:** Registro, busca, anexos e exportação sem erros.  
**Registro em:** `resolvidos/modulo_panes/`

**Decisões do responsável:**

- LC-34: **o Mantenedor atribui a outro militar, ao criar a pane e depois.** Respondida em 22/12/2026.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-32 | Responder com mensagem clara quando o sistema ATA não existir |
| `[x]` | LC-34 | Aplicar a mesma regra de atribuição na criação e na edição, só para usuários ativos |
| `[x]` | LC-110 | Avisar que o militar está indisponível ao escolher o responsável, sem bloquear (parte final) |
| `[x]` | LC-36 | Exportar com o horário de Brasília |
| `[x]` | LC-37 | Paginar a lista de panes. A de inspeções é corrigida na etapa 7 |
| `[x]` | LC-10 | Exibir o anexo em PDF sem `<iframe>` |
| `[x]` | LC-38 | Fazer o atalho "Registrar pane" abrir o formulário |
| `[x]` | LC-39 | Permitir retirar o sistema ATA de uma pane |
| `[x]` | LC-40 | Tornar `papel` útil ou retirá-lo |
| `[x]` | LC-42 | Corrigir comentários que citam PostgreSQL |

**Como validar:**

- Como Mantenedor, registrar uma pane para outro militar e, depois, delegá-la a mais um. Um militar com evento hoje no Calendário aparece com o aviso.
- Como Encarregado, editar a pane e escolher "Sem sistema definido".
- Anexar um PDF, visualizar e baixar.
- Conferir o total da lista e a hora de abertura nos detalhes.
- Exportar por `/panes/export?format=xlsx`. Não há botão na tela.

### Etapa 7 · Inspeções

**Objetivo:** Ordem de Inspeção sempre gerada e com autoria registrada.  
**Registro em:** `resolvidos/modulo_inspecoes/`

**Decisões do responsável:**

Respondidas em 22/12/2026.

- LC-108, parte 3: **o Inspetor pode executar tarefa do checklist.** O nome de quem executou fica registrado.
- LC-108, parte 4: **tipos e catálogo ficam como estão.** A API aceita Encarregado e Administrador; a tela é só do Administrador.
- LC-64: **um militar pode lançar a tarefa feita por outro.** Fica registrado também quem lançou.
- LC-62: **abrir inspeção de tipo sem tarefas só avisa,** sem bloquear.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-60 | Tratar o texto digitado antes de colocá-lo no PDF |
| `[x]` | LC-64 | Registrar quem cancelou, quando, e quem lançou cada tarefa |
| `[x]` | LC-63 | Devolver a aeronave ESTOCADA à situação anterior |
| `[x]` | LC-62 | Não incluir tarefa desativada e avisar quando o tipo não tiver tarefas |
| `[x]` | LC-61 | Exportar todas as linhas ou avisar o corte |
| `[x]` | LC-65 | Corrigir trigrama vazio, horário e ordem do inventário no PDF; renomear a coluna "SILOMS" |
| `[x]` | LC-37 | Paginar a lista de inspeções, com o componente já usado em Panes e Pedidos (parte final) |
| `[x]` | LC-66 | Mostrar o aviso "Sem duração cadastrada" |
| `[x]` | LC-67 | Ajustar o texto da confirmação à RN-15 |
| `[x]` | LC-68 | Remover o template antigo sem rota |

**Como validar:**

- Abrir uma inspeção do tipo ESP: o aviso "sem tarefas" aparece, e a abertura funciona.
- Abrir uma inspeção do tipo Y com `<b>teste` nas observações.
- Lançar uma tarefa em seu nome e outra com um colega em **Executado por**. A segunda mostra "lançado por".
- Imprimir a Ordem de Inspeção e o checklist. O texto sai como foi digitado, e a última página traz "S/N no SAA29".
- Cancelar a inspeção: a tela mostra quem cancelou e quando, e o aviso informa a situação da aeronave.
- Na lista, conferir o total no rodapé.

### Etapa 8 · Encarregado e Pedidos

**Objetivo:** Nenhuma alteração escondida do Encarregado.  
**Registro em:** `resolvidos/modulo_encarregado/` e `resolvidos/modulo_pedidos/`

**Decisões do responsável (23/12/2026):**

- LC-73: a alteração fica na tela até alguém dar ciência, com o botão "Dar ciência em todos" por categoria.
- LC-75: pedido para aeronave inativa é aceito, com aviso.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-72 | Mostrar o número que saiu em troca feita no mesmo dia |
| `[x]` | LC-73 | Avisar o corte acima de 100 itens e aplicar a decisão sobre os 90 dias |
| `[x]` | LC-74 | Conferir se o registro existe antes de dar ciência |
| `[x]` | LC-75 | Validar textos e aeronave do pedido, permitir limpar a observação e registrar o autor da exclusão |
| `[x]` | LC-76 | Corrigir a paginação dos pedidos |

**Como validar:**

- Como Mantenedor, trocar um número de série no Inventário duas vezes. Como Encarregado, abrir **Ciência de Alterações**: os cartões mostram o serial que saiu e o que entrou, com o horário certo.
- Dar ciência em um item e desfazer.
- Clicar em **Dar ciência em todos** numa categoria, confirmar e desfazer.
- Criar um pedido. Alterar e apagar a observação.
- Escolher uma aeronave inativa, se houver, e conferir o aviso.
- Excluir o pedido, marcar **Ver excluídos** e conferir quem excluiu e quando. Restaurar e atender.
- Buscar o pedido sem acento.

### Etapa 9 · Calendário

**Objetivo:** Calendário sem erros nem textos incorretos.  
**Registro em:** `resolvidos/modulo_calendario/`

**Decisões do responsável (23/12/2026):**

- O dono do evento e o Encarregado também podem excluir, além do Administrador.
- O ícone sai dos tipos de evento, porque repetia o nome no Calendário.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-69 | Tratar data vazia ou sem fuso na edição |
| `[x]` | LC-70 | Mostrar os dias vizinhos, indicar eventos ocultos, corrigir a visão anual e avisar erros |
| `[x]` | LC-71 | Corrigir a acentuação e os caracteres corrompidos |
| `[x]` | LC-114 | Gravar sem erro com o sistema aberto em duas abas (vale para todas as telas) |

**Como validar:**

- Abrir o **Calendário** e conferir os textos. No mês, os dias cinza do começo e do fim também mostram os eventos.
- Criar um evento que atravesse três meses e abrir a visão **Ano**: ele conta nos três.
- Editar o evento e excluir, como dono e como Encarregado.
- **Duas abas:** abrir **Novo Evento** e preencher; em outra aba, abrir **Panes**; voltar e salvar. Repetir em outra tela, como Pedidos.
- Em **Configurações**, conferir os tipos "Férias" e "Serviço", com as mesmas cores e sem a coluna Ícone. No Calendário, o nome aparece uma vez só.

### Etapa 10 · Publicações

**Objetivo:** Substituir o módulo de manuais pelo `manuais-a29`, rodando dentro do SAA29.  
**Plano:** [`14_plano_incorporacao_manuais_a29.md`](../modulo_publicacoes/14_plano_incorporacao_manuais_a29.md)  
**Registro em:** `resolvidos/modulo_publicacoes/`

**Decisão do responsável (23/12/2026):** incorporar o `manuais-a29` com todas as funções. A maior parte dos achados abaixo se encerra com a retirada do módulo atual. O destino de cada um está no plano.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-113 | Trocar de documento no explorador sem erro |
| `[x]` | LC-01 | Mover os PDFs para a pasta definitiva antes de limpar a temporária |
| `[x]` | LC-06 | Não derrubar envio em andamento quando um worker inicia |
| `[x]` | LC-77 | Registrar a falha e encerrar o job com mensagem |
| `[x]` | LC-78 | Gravar o snapshot e o hash, e apagá-los com a edição |
| `[x]` | LC-79 | Corrigir a mensagem sobre edição arquivada |
| `[x]` | LC-80 | Não limpar envio que ainda está ativo |
| `[x]` | LC-81 | Contar uma abertura por documento, e não por parte lida |
| `[x]` | LC-82 | Apagar os arquivos só depois do commit e proteger a edição vigente |
| `[x]` | LC-83 | Conferir o processo antes de encerrá-lo e limpar os arquivos temporários |
| `[x]` | LC-84 | Tratar envio aberto em outra aba e ETag ausente |
| `[x]` | LC-85 | Validar publicações avulsas e exibir a aplicabilidade |
| `[x]` | LC-26 | Encerrar com a retirada do envio antigo (10.6) |
| `[x]` | LC-87 | Encerrar com a retirada do envio antigo (10.6) |
| `[x]` | LC-86 | Avisar quando o índice estiver corrompido |
| `[x]` | LC-88 | Corrigir a trilha e a árvore ao abrir pela busca |
| `[x]` | LC-89 | Avisar o corte de 20 resultados do FIM |
| `[x]` | LC-90 | Não perder clique durante o desenho da página |
| `[x]` | LC-91 | Sincronizar índice e banco, ignorar relatórios e não fixar o nome do FIM |

**Como validar:**

- Seguir a coluna "Como validar" de cada etapa do plano (10.1 a 10.6).

### Etapa 11 · Limpeza final

**Objetivo:** Remover sobras, deixar seeds e scripts confiáveis e concluir a troca das credenciais.  
**Registro em:** `resolvidos/core_infra/`

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-106 | Trocar as chaves do R2 e as senhas expostas (**ação do responsável**). A limpeza do histórico do Git fica para antes do lançamento final |
| `[x]` | LC-101 | Corrigir ou remover `limpar_dados_producao.py`. **Não executar até lá** |
| `[x]` | LC-103 | Permitir repetir os seeds sem duplicar nem sobrescrever dados |
| `[x]` | LC-98 | Remover restos de desenvolvimento e traduzir a mensagem em inglês |
| `[x]` | LC-104 | Ajustar o caminho dos geradores de checklist |
| `[x]` | LC-105 | Remover arquivos que sobraram na raiz |
| `[x]` | LC-115 | Permitir criar um banco novo pelas migrations (encontrado na etapa) |
| `[x]` | LC-116 | Acentuar as mensagens de Inspeções (encontrado na revisão) |
| `[x]` | LC-117 | Recusar campo obrigatório só com espaços (encontrado na revisão) |
| `[x]` | LC-118 | Não pedir login fora de hora ao trocar de página (encontrado na revisão) |

**Como validar:**

- Criar um banco novo do zero e abrir o sistema.

### Etapa 12 · Hospedagem

**Objetivo:** Deixar o sistema pronto para uma nova VPS, em Python.  
**Registro em:** `resolvidos/core_infra/`

**Decisões do responsável:**

- Quando contratar a hospedagem. O código foi corrigido antes, em 24/12/2026, junto com as oficinas. A validação espera o servidor: [`ROTEIRO_SERVIDOR.md`](../oficinas/ROTEIRO_SERVIDOR.md).

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-05 | Restaurar do R2 só quando não houver banco local e confirmar cada backup |
| `[x]` | LC-17 | Corrigir o `APP_ENV` e retirar a instalação de pacotes da partida |
| `[x]` | LC-18 | Identificar o IP real atrás do proxy |
| `[x]` | LC-19 | Executar as tarefas de fundo uma única vez |

**Como validar:**

- Reiniciar o contêiner e confirmar que nenhum dado volta no tempo.

### Etapa 13 · Mobile (adiada)

**Objetivo:** Retomar a versão para celular, hoje um esboço.  
**Registro em:** na pasta do módulo de cada achado.

Por decisão do responsável, em 22/12/2026, nada do que é só do celular é corrigido antes das pendências críticas. A ordem em relação à etapa 12 pode mudar.

> Oito itens validados pelo responsável em 28/12/2026, no computador, e na `development`. LC-119 e LC-124 foram validados em 29/12/2026, no celular. Falta o LC-120.

**Decisões do responsável:**

- LC-109: "em estoque" é todo item sem instalação ativa. **Confirmado em 28/12/2026.**
- LC-121: o mantenedor pode cadastrar S/N novo pelo celular. Remover não pergunta sobre defeito.

| | Achado | Correção prevista |
|:-:|---|---|
| `[x]` | LC-09 | Mostrar a prévia da foto no celular sem afrouxar a CSP |
| `[x]` | LC-56 | Mostrar no celular a data prorrogada |
| `[x]` | LC-92 | Abrir manuais do celular no layout mobile |
| `[x]` | LC-95 | Não contar aeronave ESTOCADA como disponível no celular |
| `[x]` | LC-109 | Permitir instalar pelo celular um item sem instalação ativa |
| `[x]` | LC-121 | Instalar e trocar pelo S/N da plaqueta, mesmo não cadastrado |
| `[x]` | LC-122 | Mostrar na pane os procedimentos do FIM e os manuais do sistema |
| `[x]` | LC-123 | Pôr a solução aplicada logo abaixo da descrição da pane |
| `[x]` | LC-119 | Aceitar foto de até 5 MB, comprimir no servidor e avisar quando passar |
| `[x]` | LC-124 | No celular, tirar foto ou anexar da galeria |
| `[~]` | LC-120 | Deixar legíveis os títulos das telas `/m/` |
| `[ ]` | LC-125 | Melhorar o contraste dos avisos e dos botões azuis |

**Como validar:**

- Percorrer as telas `/m/` em um celular.
- Em Inventário, trocar um equipamento por um S/N novo e por um que está em outra aeronave.
- Em uma pane com sistema, abrir um procedimento do FIM e um manual.

## 4. Cuidados até a correção chegar

Nenhum no momento.

## 5. Verificação em aberto: planilha real do SILOMS

**Prazo:** quando houver oportunidade. É pendência, mas **não impede o andamento do projeto**, por decisão do responsável em 24/12/2026.

- [ ] Os P/N e os códigos de posição da planilha batem com os do SAA29 (poucas linhas em "Não localizado").
- [ ] Os números de série exibidos são iguais aos da planilha.
- [ ] Equipamento desinstalado: a linha some da planilha ou fica sem S/N?
- [ ] Existem P/Ns com finais diferentes entre aeronaves?
- [ ] A carga inicial em cópia do banco grava só o que está na planilha.

Até essa verificação, a carga inicial **não** deve ser feita no banco definitivo.
