# SAA29 – Manual do Usuário e Operação

> Atualizado em 24/12/2026.

## 1. Introdução e Propósito do Projeto
O **SAA29 (Sistema de Gestão de Panes – Manutenção A-29)** foi desenvolvido para centralizar, simplificar e dar transparência à gestão da manutenção da frota A-29, por oficina: Eletrônica (ELT) e Elétrica (ELE). O foco principal é garantir que a informação sobre o estado das aeronaves e componentes flua sem ruídos entre quem executa a manutenção e quem a gerencia.

### Princípios do Sistema
*   **Simplicidade:** Interfaces diretas para ações rápidas no pátio ou oficina.
*   **Transparência:** Todos os níveis veem o mesmo estado atual da frota.
*   **Rastreabilidade:** Cada ação (abertura de pane, instalação de rádio, conclusão de inspeção) é registrada com autor e data.

---

## 2. Visão Geral dos Módulos

### 🔀 As duas oficinas
Cada pane, tarefa de inspeção, equipamento, vencimento e pedido tem a sua oficina. Você vê e altera o que é da sua. O Administrador pode liberar a consulta a uma janela da outra, sem alteração. Abrir pelo endereço um registro que não é seu mostra "não encontrado".

A situação da aeronave é uma só: a pane aberta de qualquer oficina a deixa indisponível, e cada uma vê apenas que há pendência na outra.

Quem acompanha as duas tem, no alto da tela, as pills **ELT** e **ELE**. Clicar marca ou desmarca, e as listas e os totais mostram só as marcadas. Com nenhuma ou com todas marcadas, aparece tudo. Cada entrada no sistema começa sem nenhuma marcada. As etiquetas dizem de quem é cada registro.

Enquanto só uma oficina estiver ativa, nada disso aparece.

### 📊 Dashboard
Resumo da situação: status de cada aeronave, panes críticas, vencimentos, inspeções ativas, calendário da semana e quem está indisponível hoje. Quem acompanha as duas oficinas vê, junto de cada total, a parte de cada uma, quando as duas estão à vista. Com uma pill marcada, **Efetivo hoje** mostra só quem atua naquela oficina, incluindo quem atua nas duas.

Em **Inspeções Ativas**, a DPE mais próxima vem primeiro. O mantenedor vê até sete, só as que têm cartão pendente da sua oficina. O Encarregado, o Inspetor e o Administrador veem todas as abertas, e as que já têm todos os cartões cumpridos ficam em verde claro. A página de Inspeções continua com a lista completa.

### ✈️ Frota (Aeronaves)
Consulta das aeronaves. O status muda sozinho:
*   abriu pane → **Indisponível**;
*   abriu inspeção → **Inspeção**;
*   sem pane aberta e sem inspeção ativa → **Disponível**.

Encarregado e Administrador também mudam o status à mão, mesmo com pane aberta, e podem inativar e reativar uma aeronave.

### 🛠️ Panes
Uma "pane" é qualquer discrepância encontrada.
*   A coluna **Seção** da lista diz de quem ela é: ELT, ELE ou as duas, na pane em conjunto. Cada um vê só as da própria oficina.
*   Registro de descrição, sistema afetado (ATA), fotos e PDFs.
*   Histórico de quem trabalhou e de como foi resolvida.
*   Qualquer militar pode atribuir a pane a si ou a um colega. A tela avisa se ele estiver indisponível hoje.

### 📦 Inventário
Mostra qual equipamento (S/N) está em cada posição da aeronave, com instalação, remoção e histórico. Faça a instalação pelo computador: no celular, a lista de itens disponíveis ainda aparece vazia.

**Conferir com SILOMS:** escolha a aeronave e a planilha baixada do SILOMS para ver as diferenças entre os dois sistemas. Nada é alterado, e a tabela pode ser impressa para a conferência na aeronave. O PDF segue o filtro escolhido; para imprimir tudo, use "Todas".

### ⏳ Vencimentos
Prazos de calibração e teste de cada equipamento. O aviso começa 30 dias antes, ou no prazo que o Administrador definir para aquele tipo de controle. Se o prazo precisar de extensão, o Encarregado ou o Inspetor registra a prorrogação com o número do documento. Para lançar uma execução com data anterior à última, confirme e informe o motivo.

### 📅 Inspeções
Revisões programadas (Y, A, C e outras), com lista de tarefas e data prevista de entrega (DPE). Permite imprimir a Ordem de Inspeção e o checklist. Ao lançar uma tarefa feita por um colega, escolha o nome dele em **Executado por**. Com as duas oficinas em uso, cada uma tem as suas tarefas e aperta o seu **Finalizar**: a última encerra a inspeção.

### 🗓️ Calendário
Férias, dispensas e serviços da equipe, junto com as entregas previstas das inspeções e os vencimentos. Eventos particulares aparecem sem detalhes para os colegas.

### 📚 Publicações
Manuais técnicos da aeronave, no ícone **Manuais** do menu: navegação por manual e capítulo, leitura na própria tela e links que levam de um manual ao outro. A busca aceita palavra, código ATA, P/N ou código de falha, como `ADC 001`, e mostra o procedimento do FIM. **Lado a lado** abre dois documentos juntos. A estrela guarda manuais e documentos em **Favoritos**, e **Recentes** reabre cada um na página em que você parou. Realces, notas e desenhos feitos no visualizador são guardados sozinhos. Favoritos, histórico e anotações são só seus, em qualquer computador. Boletins e normas ficam em **Publicações avulsas**, com as aeronaves a que se aplicam.

Nos detalhes da pane, o cartão **Procedimentos do FIM** leva direto ao procedimento: digite a mensagem mostrada na aeronave, como `ADC 001`, ou escolha na lista do ATA.

### 🧾 Central de Pedidos
Acompanhamento dos pedidos de material. O número é o emitido pelo sistema da FAB; aqui ele é apenas transcrito. Marcar como atendido não altera o inventário. A oficina vem do P/N; se ele não estiver no cadastro, escolha ou deixe em branco, e o pedido aparece para as duas. Pedido excluído pode ser restaurado em **Ver excluídos**.

### 👁️ Ciência de Alterações
Lista o que mudou em panes, inspeções, inventário e vencimentos. O item fica ali até o Encarregado dar ciência, um a um ou com **Dar ciência em todos**, por categoria e por oficina. Os demais podem consultar.

### 📱 Celular (`/m/`)
Versão para a linha de voo. Cada aeronave tem quatro abas: Panes, Inspeções, Vencimentos e Inventário. Pode ser instalada na tela inicial, mas **precisa de conexão** para gravar.

### ⚙️ Configurações
Cadastros do sistema. Só o Administrador acessa. Em **Oficinas**, ele ativa ou desativa uma oficina: desativar esconde tudo o que é dela e não apaga nada. A oficina com inspeção por finalizar não pode ser desativada. Ao mudar a oficina de um P/N, os equivalentes, que só diferem depois do último hífen, mudam junto.

---

## 3. Papéis e Responsabilidades

### 🔧 Mantenedor
*   **O que faz:** registra e conclui panes, executa tarefas de inspeção, instala e remove equipamentos e registra a execução de vencimentos.
*   **O que é esperado:** registro fiel e detalhado. Boas fotos ajudam o diagnóstico.
*   **O que não pode fazer:** editar a descrição de uma pane já criada, abrir inspeções ou alterar configurações.

### 🛡️ Inspetor
*   **O que faz:** abre, acompanha, finaliza e cancela inspeções; prorroga vencimentos; cuida de pedidos, dos manuais e das publicações avulsas.
*   **O que é esperado:** rigor na conferência. É a última barreira de segurança antes do voo.
*   **Atenção:** pode executar tarefas do checklist, porque o efetivo é reduzido. O nome de quem executou fica registrado.

### 📋 Encarregado
*   **O que faz:** distribui panes, coordena inspeções, corrige o inventário, muda a situação das aeronaves, atualiza os manuais e dá ciência das alterações.
*   **O que é esperado:** visão do conjunto e prioridades claras para a equipe.

### ⚙️ Administrador
*   **O que faz:** cadastra usuários, aeronaves, equipamentos e regras de vencimento.
*   **O que é esperado:** cuidar da integridade dos dados. Não use este perfil na operação diária.

A tabela completa está em [`RBAC.md`](../architecture/RBAC.md).

---

## 4. Guia de Referência Rápida (Passo a Passo)

### "Encontrei uma falha na aeronave"
1.  Em **Panes**, clique em **Registrar Pane** (no celular, **Nova Pane**).
2.  Escolha a **aeronave** e o **sistema (ATA)** e descreva a falha.
3.  Se possível, **anexe uma foto** e salve.
4.  Depois do conserto, abra a pane, clique em **Concluir e Assinar** e descreva o que foi feito.

### "Preciso saber quais aeronaves voam amanhã"
1.  Veja o status da frota no **Dashboard**.
2.  Para as que estão em inspeção, consulte a data prevista (DPE) no **Calendário** ou em **Inspeções**.
3.  Confirme os prazos dos equipamentos em **Vencimentos**.

### "Preciso liberar uma aeronave que saiu de inspeção"
1.  Em **Inspeções**, abra a inspeção da aeronave.
2.  Confira se as tarefas obrigatórias estão **Concluídas** ou marcadas como **N/A**.
3.  Aperte **Finalizar**. Se a outra oficina participa, a aeronave só é liberada quando ela também finalizar.
4.  A aeronave volta a **Disponível** somente se não houver pane aberta nem outra inspeção ativa. Com pane aberta, ela fica **Indisponível**. O sistema informa a situação ao encerrar.

### "Fiz a calibração de um equipamento"
1.  Em **Vencimentos**, localize a aeronave e o equipamento.
2.  Abra o controle e registre a **data da execução**. O novo prazo é calculado sozinho.

### "Vou sair de férias"
1.  Abra o **Calendário** e crie um evento.
2.  Escolha o tipo, informe o início e o fim e salve.

### "Preciso consultar um manual"
1.  Em **Manuais**, escolha o manual ou pesquise uma palavra ou o código de falha.
2.  Confira a revisão indicada no alto da tela antes de usar o procedimento.

### "Chegou uma revisão nova dos manuais"
*Administrador, Inspetor ou Encarregado, num computador.*
1.  Em **Manuais**, abra **Atualizar** e clique em **Escolher pasta**. O Administrador também encontra o botão em **Configurações**. Escolha o drive do DVD, a pasta **Data** dele ou a pasta de um manual só; o sistema reconhece se é o Program ou o Program_Operational. O navegador pergunta se pode enviar os arquivos; confirme.
2.  Confira a tabela do que muda e clique em **Atualizar**. Não feche a página até o envio terminar.
3.  Se algo der errado, use **Voltar a esta revisão**. A revisão que saiu fica guardada até alguém apagar.
4.  Para consultar a edição antiga, abra o manual e use o link **Edições antigas**. Ela não vale para o serviço.

O aviso amarelo **Revisão anterior** marca um documento que o sumário cita, mas que não veio no DVD: ele é da revisão indicada no aviso.

---

**Lembre-se:** Se não está no SAA29, não aconteceu. A transparência no registro é o que garante a segurança de voo de todos.
