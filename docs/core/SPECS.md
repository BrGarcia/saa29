# SPECS — Comportamento dos fluxos do SAA29

> **Sincronizado com o código em 24/12/2026** (versão 1.5.0). Rotas e permissões estão em [`referencia-api.md`](../architecture/referencia-api.md).
> Os códigos LC indicam defeitos descritos em [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md).

## 1. Autenticação

### 1.1 Login

1. Recebe `username` e `password`.
2. Verifica se a conta está ativa e não bloqueada.
3. Compara a senha com o hash: bcrypt sobre SHA-256 em base64.
4. Emite o access token (15 min) e o refresh token (7 dias), registra o segundo no banco e grava ambos em cookies HttpOnly.

Respostas: `200`; `401` para credencial inválida ou conta bloqueada, com a mesma mensagem; `429` para excesso de requisições.

Cinco senhas erradas seguidas bloqueiam a conta por 15 minutos. Em `APP_ENV=development` o bloqueio fica desligado.

### 1.2 Renovação

1. Valida assinatura, tipo e registro do refresh token.
2. Revoga o token usado e emite um novo par.
3. O reuso de um token já trocado revoga **todas** as sessões do usuário. Nos primeiros 30 segundos responde só `409`, porque pode ser outra aba.

Trocar ou redefinir a senha encerra na hora os acessos abertos com a anterior.

### 1.3 Logout

Registra o access token na blacklist, revoga o refresh token e apaga os cookies. Responde `204`, mesmo com a sessão já expirada.

## 2. Aeronaves

### 2.1 Cadastro

- Só o Administrador. Matrícula e número de série são únicos.
- `data_inicio_operacao` é opcional e só informativa. O formulário não a pede.
- O status inicial padrão é `DISPONIVEL`.

### 2.2 Status

| Evento | Status resultante |
|---|---|
| Abrir inspeção | `INSPEÇÃO`, até encerrar a inspeção ou inativar a aeronave |
| Abrir pane, ou restaurar pane aberta | `INDISPONIVEL`. Estocada e em inspeção não mudam |
| Escolha manual, sem inspeção ativa | `DISPONIVEL`, `INDISPONIVEL` ou `ESTOCADA`, mesmo com pane aberta. Vale até a próxima pane |
| Concluir ou excluir pane, restando outra | Não muda |
| Concluir ou excluir a última pane | `DISPONIVEL`, se estava `INDISPONIVEL` |
| Encerrar a última inspeção | `ESTOCADA` se já era; `INDISPONIVEL` com pane aberta; senão, `DISPONIVEL` |
| Inativar | `INATIVA`. A inspeção ativa continua aberta |
| Reativar | Recalculado: `INSPEÇÃO` com inspeção ativa; `ESTOCADA` se já era; `INDISPONIVEL` com pane aberta ou se já era; senão, `DISPONIVEL` |

Aeronave `INATIVA` não recebe pane nem inspeção. A escolha manual, a inativação e a reativação cabem ao Encarregado e ao Administrador. Quem reativa pelas telas escolhe a situação, que só não vale com inspeção ativa.

## 3. Panes

### 3.1 Criar

1. Recebe aeronave, descrição, sistema ATA e responsável opcional.
2. Confere a aeronave e o sistema ATA (`404` se não existirem) e o responsável, que precisa estar ativo (`409`).
3. Troca descrição vazia por `AGUARDANDO EDICAO`.
4. Grava a pane `ABERTA`, com autor e data, e atualiza o status da aeronave.

### 3.2 Editar

- `descricao` e `sistema_ata_id`: só com a pane `ABERTA`, por Encarregado, Inspetor ou Administrador.
- `comentarios`: qualquer perfil, mesmo com a pane resolvida.
- Outros campos, como `status`, são recusados com `422`.
- `sistema_ata_id: null` retira o sistema.
- Depois de criada, a pane pode receber mais responsáveis, com a mesma regra da criação. A tela avisa se o militar está indisponível hoje, sem impedir.

### 3.3 Concluir

1. Recebe a observação, opcional.
2. Marca como `RESOLVIDA`, com data e autor, inclui o autor entre os responsáveis e recalcula o status da aeronave.
3. Pane já resolvida responde `409`.

### 3.4 Anexos

- Aceita JPG, PNG, HEIC, HEIF e PDF. O conteúdo real do arquivo precisa combinar com a extensão.
- Imagens são convertidas, reduzidas e otimizadas em segundo plano.
- O armazenamento é local ou no R2.
- Se o tratamento falhar, vale a foto original. O anexo que nem assim for gravado, ou ficar mais de 30 minutos em processamento, aparece com erro.

### 3.5 Responsáveis

Qualquer perfil atribui a pane a qualquer militar ativo, ao criar e depois. Não há rota para retirar um responsável.

## 4. Inventário

### 4.1 PN, slot e item

- O PN é único. O slot é único por posição e sistema. O número de série é único dentro do PN.
- Item novo herda os controles do seu PN.
- Criar, alterar, inativar ou excluir grava uma linha de auditoria. Excluir exige justificativa.
- Slot ocupado não pode ser removido.

### 4.2 Instalar e remover

1. A instalação recebe item, aeronave, **slot** e data.
2. O P/N do item precisa ser compatível com o da posição, que deve estar ativa. São compatíveis os P/N iguais ou que só diferem depois do último "-".
3. Só pode haver uma instalação ativa por item e por posição. A anterior do mesmo item é encerrada.
4. A remoção registra a data e quem removeu, sem apagar quem instalou. É recusada se for anterior à instalação ou repetida.

O `status` do item não muda em nenhuma das operações, o que deixa vazia a lista de itens disponíveis no celular (LC-109).

### 4.3 Ajuste

1. Recebe aeronave, slot e número de série real.
2. Se o item estiver em outra posição, na mesma aeronave ou em outra, exige confirmação da transferência. A posição de origem fica desinstalada.
3. Encerra a instalação anterior e cria a nova.

### 4.4 Importação por planilha

1. `preview` lê o XLSX, compara com os slots e devolve a prévia com um token válido por 15 minutos.
2. `process` aplica as posições daquela prévia.

Posições ausentes da planilha não são alteradas. A carga troca equipamentos de posição dentro da aeronave, mas não tira nada de outra. No fim, a tela lista o que não foi importado.

## 5. Vencimentos

### 5.1 Regras

- A periodicidade, em meses, é definida para cada par de **PN e tipo de controle**.
- A data de vencimento é gravada na execução. O status correto é calculado na leitura:

| Condição | Status |
|---|---|
| Prorrogação ativa, com mais de 7 dias pela frente | `PRORROGADO` |
| Prorrogação ativa, com 7 dias ou menos | `VENCENDO` |
| Data vencida ou sem execução registrada | `VENCIDO` |
| Vence em até 30 dias | `VENCENDO` |
| Demais casos | `OK` |
| Posição sem item | `DESINSTALADO`, na matriz |

A regra é a mesma na tela Vencimentos, no Dashboard, nos PDFs e no Calendário. A coluna `status` do banco só muda na execução e não é usada para exibir.

### 5.2 Execução

Atualiza a última execução, calcula o novo vencimento, encerra a prorrogação ativa e grava o histórico. Data anterior à última execução exige confirmação e motivo.

### 5.3 Prorrogação

Exige número do documento e de 1 a 365 dias, somados ao prazo que está valendo. Só uma pode estar ativa por controle. Cancelar faz voltar a anterior, se houver.

## 6. Inspeções

1. A abertura recebe a aeronave e um ou mais tipos, e copia as tarefas ativas dos modelos, sem repetir. Tipo sem tarefas só gera aviso. Não pode haver duas inspeções ativas do mesmo tipo na mesma aeronave.
2. A data prevista de entrega soma ao início a maior duração entre os tipos e aceita ajuste manual.
3. A primeira tarefa resolvida leva a inspeção a `EM_ANDAMENTO`. Qualquer perfil executa tarefas e pode lançar a que foi feita por outro militar: ficam gravados quem executou e quem lançou.
4. A conclusão exige todas as tarefas obrigatórias resolvidas (`CONCLUIDA` ou `N/A`).
5. Inspeção concluída ou cancelada não pode ser editada, e guarda quem a encerrou e quando.
6. Conclusão e cancelamento recalculam o status da aeronave.

## 7. Calendário

- Todos criam eventos próprios. Encarregado e Administrador gerenciam os de terceiros. Quem pode editar um evento também pode excluí-lo.
- Evento privado de outra pessoa aparece como "Particular", sem observações, para quem não é Encarregado nem Administrador.
- As entregas previstas das inspeções e os vencimentos aparecem apenas para leitura. O vencimento é agrupado por aeronave e dia.

## 8. Manuais e publicações

- Todos consultam os manuais em `/manuais`. A consulta não é registrada.
- Administrador, Inspetor e Encarregado atualizam, um manual por vez ou vários juntos. O manual que sai fica guardado: dá para consultá-lo e para voltar a ele.
- Documento que o sumário cita e a mídia não trouxe é completado com o da revisão anterior, com aviso na tela e na impressão.
- Só uma operação no acervo por vez.
- Nos detalhes da pane, a mensagem de falha leva ao procedimento do FIM. Sem mensagem, a tela lista todos os do ATA da pane.
- Publicação avulsa (BO, BS, NPO, BT) sem aeronave marcada vale para a frota inteira. Ela não pode substituir a si mesma, e só um anexo é o principal.

## 9. Pedidos

1. O usuário digita o número emitido pelo sistema da FAB, que é único (`409` se repetido).
2. `EMERGENCIA` exige `numero_emergencia`.
3. `PENDENTE` pode ir a `ATENDIDO` ou `CANCELADO`, ambos finais. Cancelar exige motivo.
4. Atender é só uma marcação: não altera o inventário.
5. Aeronave inativa é aceita, com aviso na tela.
6. A exclusão é reversível e guarda autor e data, assim como a restauração.

## 10. Encarregado

Reúne conclusões de panes, execuções de tarefas, movimentações de inventário e eventos de vencimento. O item fica na tela até alguém dar ciência, sem prazo. A tela mostra os 100 mais recentes de cada categoria e o total. A carga inicial do inventário, sem autor, não entra.

A ciência é única para todos, pode ser dada em uma categoria inteira, pode ser repetida sem erro e pode ser desfeita.

O Encarregado pode escrever uma observação em qualquer item e, no inventário, escolher o motivo: Retirada temporária, Troca experimental, Pane confirmada ou Correção de S/N. Os dois são opcionais. A troca de uma peça é um item só, e a ciência vale para a que saiu e a que entrou.

## 11. Padrões gerais

- Erros de negócio viram `400`, `401`, `403`, `404`, `409` ou `422`; excesso de requisições, `429`.
- Identificadores são UUID. Valores fora dos enums são recusados.
- Dados da API passam por `escapeHtml` antes de entrar na página.
- Nenhum script inline: ver [`CSP.md`](../methodology/CSP.md).
