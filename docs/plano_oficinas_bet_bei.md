# Duas oficinas no SAA29: BET (Eletrônica) e BEI (Elétrica)

> **Siglas:** este plano usa BET e BEI para as oficinas. Em 25/12/2026 elas passaram a ELT (Eletrônica) e ELE (Elétrica); BET e BEI ficaram só como especialidade do militar.

A mudança cabe no sistema atual, com uma aplicação, um banco e um login. A oficina vira um cadastro, cada conta diz em quais oficinas o militar atua, e o servidor filtra tudo por isso. O sistema é construído inteiro para as duas, vai ao servidor só com a Eletrônica e recebe a Elétrica depois do período de testes.

As seções 1 a 7 seguem as suas respostas aos 41 itens, dadas em 24/12/2026. O plano continua aberto a mudanças depois da entrevista com o efetivo da Elétrica (item 41).

## 1. Arquitetura proposta
- Hoje o sistema não conhece oficina: quase toda consulta está aberta a qualquer usuário logado.
- A oficina vira um cadastro com sigla e nome. Começa com BET e BEI e aceita Motores, Célula e Hidráulica depois, sem refazer o banco.
- A Elétrica nasce cadastrada, mas **inativa**. Enquanto houver uma só oficina ativa, o seletor e as etiquetas não aparecem.
- Os quatro perfis continuam iguais. O perfil diz o que a pessoa pode fazer; a oficina diz em quais registros.
- **Compartilhados:** aeronaves, manuais, publicações avulsas, capítulos ATA e tipos de inspeção, de controle e de evento.
- **De cada oficina:** panes, P/N, posições, itens, vencimentos, tarefas de inspeção e pedidos.
- **Das duas ao mesmo tempo:** a pane em conjunto e a inspeção, que é uma só por aeronave, com as tarefas de cada oficina.
- Descartei dois sistemas ou dois bancos, que duplicariam a frota e os logins, e perfis como `MANTENEDOR_BEI`, que obrigariam a rever a permissão de cada rota.

## 2. Banco de dados
Tabelas novas:
- `oficinas`: sigla, nome e se está ativa.
- `usuario_oficinas`: em quais oficinas o militar atua.
- `usuario_consultas`: quais janelas de outra oficina ele só consulta.
- `pane_oficinas`: com qual oficina a pane está agora, uma ou as duas.
- `pane_mudancas`: cada troca de oficina, com motivo, quem e quando.
- `inspecao_oficinas`: quais oficinas participam da inspeção, quem finalizou cada uma e quando.
- `aeronave_horas`: cada lançamento de horas de voo, com data e autor.

Campos novos:
- `panes`: código gravado (001/BET/27), oficina de origem e oficina que resolveu.
- `modelos_equipamento`, `tarefas_catalogo` e `inspecao_tarefas`: oficina, obrigatória.
- `pedidos`: oficina, opcional.
- `tipos_controle`: antecedência do aviso, em dias. Os cinco de hoje ficam com 30.
- `sistemas_ata`: nenhum campo novo, mas a lista passa de 8 para os 42 capítulos do AMM Parte 1 (1651).

Regras:
- Posições, itens, instalações e vencimentos herdam a oficina do P/N. Anexos e responsáveis herdam da pane.
- Tudo o que existe hoje vira BET. As 12 panes são de teste e ganham a sigla: 001/26 vira 001/BET/26.
- Os Encarregados de hoje começam atuando nas duas oficinas. `especialidade` vira uma lista e sugere a oficina no cadastro, mas não dá acesso sozinha.
- O ensaio de migration que fiz em uma cópia do banco era do desenho anterior. Ele será refeito antes da etapa 1.

## 3. Controle de acesso
- Um ponto único, em `app/bootstrap/dependencies.py`, define o que cada um enxerga, lido do cadastro a cada requisição. A mudança no cadastro vale na hora, e login e token não mudam.
- **Atua em:** o militar trabalha nos registros daquela oficina, dentro do que o perfil dele permite.
- **Só consulta:** vê a janela liberada da outra oficina (Panes, Inspeções, Inventário, Vencimentos, Pedidos ou Ciência), sem alterar nada.
- Toda conta nova começa só com a própria oficina, e as consultas vêm desmarcadas. Só o Administrador altera, como já é hoje, e ele vê tudo.
- O Encarregado e o Inspetor seguem o próprio cadastro. Hoje os Encarregados têm as duas; quando a Elétrica tiver o seu, basta desmarcar.
- Abertos a todos: Frota, Efetivo, férias e serviços do Calendário, manuais e publicações avulsas.
- Registro de outra oficina, sem permissão, responde 404 pela URL, como se não existisse. Listas, totais, exportações e PDFs filtram na consulta ao banco.
- A situação da aeronave sempre olha todas as oficinas.
- Um teste automático percorre as rotas (115 nos nove módulos afetados) e reprova a que não filtrar nem estiver na lista de exceções.

## 4. Interface
- **Seletor "Ambas, BET, BEI"** na barra superior, só para quem vê mais de uma oficina ativa. Volta para "Ambas" a cada login. Ele filtra a tela, mas não muda permissão.
- **Etiquetas BET e BEI** em formato pill, só com contorno: BET verde e BEI amarela. O fundo colorido continua significando situação. Nas listas, uma faixa lateral acompanha a cor.
- **Frota:** as etiquetas mostram qual oficina tem pane aberta. Quem não tem acesso à outra vê só "Há pendência em outra oficina".
- **Panes:** a oficina é escolhida na abertura, com a opção de conjunto, e o botão "Mudar oficina" pede uma frase sobre o que já foi testado.
- **ATA:** a lista abre com os cinco capítulos mais usados pela oficina, e os outros vêm em seguida, por número.
- **Inspeções:** todas as oficinas veem a inspeção, e cada uma vê só os próprios cartões. Quem não tem nada a cumprir lê "Sem cartões abertos".
- **Finalizar:** o cabeçalho da inspeção tem um botão por oficina participante, com popup de confirmação. Quando todas finalizam, a aeronave é liberada.
- **Pedidos:** a oficina é preenchida pelo P/N. Se ele não for conhecido, a pessoa escolhe ou deixa em branco.
- **Dashboard:** o total com a parte de cada oficina, nos cards de hoje.
- **Nomes:** "MANUTENÇÃO A-29" no login e na visão das duas oficinas. O Mantenedor vê o nome da oficina dele, e cada PDF leva o da oficina a que pertence.
- O agrupamento dos ícones da barra superior fica para depois.

## 5. Impacto nas funcionalidades atuais
- **Sem mudança:** Manuais e Publicações avulsas.
- **Mudança pequena:** Aeronaves (horas de voo e etiquetas), Pedidos e Calendário.
- **Mudança média:** Efetivo, com o acesso no cadastro; Inventário e Vencimentos, que filtram pelo P/N; Dashboard e Ciência, que cruzam os outros módulos.
- **Mudança maior:** Panes, com código gravado, conjunto e troca de oficina; e Inspeções, com tarefas por oficina.
- **Ordem de Inspeção:** uma por oficina, com as tarefas, o inventário e os vencimentos dela.
- **Checklist:** o da Eletrônica não muda. O da Elétrica será feito durante o projeto, e o botão só aparece quando ele existir.
- **Planilha do SILOMS:** continua uma por aeronave, e cada oficina confere só as próprias posições. Falta confirmar com uma planilha real.
- **Celular:** usa as mesmas rotas, então fica protegido. O ajuste visual continua adiado.

## 6. Plano de implementação
Cada etapa tem branch própria, backup do banco e teste com você antes do merge. Em cada uma, o banco e o back-end vêm primeiro, e a Eletrônica continua funcionando ao final. A Elétrica é testada com contas fictícias, em um banco de teste.

1. **Estrutura:** registrar a decisão (ADR-007), criar as tabelas e os campos das duas oficinas, o acesso na conta do militar, o ponto único de controle e os 42 capítulos ATA.
2. **Panes, como piloto:** código novo, conjunto, "Mudar oficina", situação da aeronave e os cinco ATA mais usados. Você aprova o padrão antes de eu repeti-lo.
3. **Vencimentos e inventário:** os vencimentos vêm logo depois das panes, mas dependem do P/N e do S/N, então os dois andam juntos. Entram também a planilha do SILOMS, a antecedência do aviso e as horas de voo.
4. **Inspeções:** cartões por oficina, abertura para uma ou para as duas, "Finalizar" por oficina e uma Ordem para cada.
5. **Pedidos, Calendário, Dashboard e Ciência.**
6. **Telas das duas oficinas e fechamento:** seletor, etiquetas e nomes, varredura de todas as rotas, teste com uma conta de cada perfil e documentação.
7. **Servidor, só com a Eletrônica:** contratar a VPS, concluir a etapa 12 do roteiro de correções (hospedagem) e começar o período de testes, de cerca de seis meses. Antes, os registros de teste saem do banco, com backup e a sua autorização.
8. **Entrada da Elétrica:** receber as planilhas preenchidas, fazer a carga, criar as contas e ativar a oficina.

**Modelos de planilha**, em `docs/modelos_carga/`:
- `modelo_panes_antigas.xlsx`: o histórico de panes, todas já resolvidas.
- `modelo_inventario_controles.xlsx`: P/N, posições, S/N, tipos de controle, controles e efetivo.

**Fica para depois:** ciclos, vencimento por horas de voo, listas reais de tarefas e agrupamento da barra superior.

## 7. Riscos e pontos de atenção
- **Liberar aeronave com pane aberta.** Se a situação da aeronave fosse filtrada por oficina, fechar a última pane da BET liberaria uma aeronave com pane da BEI. Terá teste próprio.
- **Encerrar a inspeção cedo demais.** Quem só vê os próprios cartões não percebe que a outra oficina ainda trabalha. Por isso cada oficina finaliza a sua, e isso terá teste próprio.
- **Vazamento fora das telas.** Quatro exportações (panes, inspeções, pedidos e inventário) não têm botão, mas respondem pela URL. Anexos, PDFs, totais e histórico também precisam do filtro.
- **Ciência em lote.** Com o seletor em BET, a ciência de todos os itens não pode marcar os da BEI que o Encarregado não viu.
- **Pedido sem oficina.** Aparece para as duas, com a etiqueta "Sem oficina", para não se perder.
- **Horas de voo atrasadas.** O lançamento é manual e semanal, então o número pode ter até uma semana de atraso. O aviso por horas vai precisar de folga.
- **Carga da Elétrica.** Todo controle nasce vencido. Por isso a planilha exige a data da última execução e mostra o próximo vencimento, para comparar com o controle atual da oficina.
- **Estrutura pronta antes da entrevista.** A Elétrica pode pedir algo que não previmos. O cadastro de oficinas e de tipos de controle absorve boa parte; o que não couber vira etapa nova.
- **Registros de teste.** Se ficarem no banco, ocupam os primeiros números de pane e distorcem os totais e os ATA mais usados.
- **Dados fora deste computador.** No servidor, o sistema passa a ser acessível pela rede. Os achados da etapa 12 precisam estar resolvidos antes, com HTTPS e backup conferido.
- **Testes atuais.** Cerca de 80 pontos precisam passar a informar a oficina. É mecânico, mas pesa nas etapas 1 a 4.
- **Projetos futuros.** A tela de TV e a API para o Claude precisam usar o mesmo filtro.

## Para você confirmar

Os 41 itens estão respondidos. As linhas TRÉPLICA e FECHADO registram o que ficou decidido, no documento ou pelo chat, e as sugestões ficam como histórico. Onde uma tréplica antiga diferir das seções 1 a 7, valem as seções.

### Oficina e efetivo

**1. O que a BEI faz.** Na FAB, BEI é a especialidade "Eletricidade e Instrumentos", e o seu pedido fala só em Elétrica. A oficina cuida também dos instrumentos? Isso define o nome nas telas e de quem são alguns equipamentos de hoje.

RESPOSTA: Sim, eletrica é o termo corriqueiro que utilizamos, Eletricidade e Instrumentos indica a formacao tecnica do mantenedor, Sargento em via de regra BET trabalha na oficina de eletronica e o sargento BEI trabalha na secao de eletrica e instrumentos, o termo eletrica eh de uso corriqueiro.

TRÉPLICA: Entendido. As telas dizem "Eletrônica" e "Elétrica". BET e BEI ficam como sigla da oficina, no código das panes e nas etiquetas. No cadastro, especialidade e oficina são campos separados: a primeira é a formação, a segunda é onde o militar trabalha.

**2. Inspetor.** O pedido não cita esse perfil. Ele vê uma oficina ou as duas?

Sugestão: a do cadastro dele, que pode ser BET, BEI ou Ambas.

RESPOSTA: O Inspetor possui apenas uma especialidade BET ou BEI pois a especialidade diz resieto a sua formacao tecnica, porem como inspetor ele pode julgar o trabalho tanto da oficina de Eletronica como da oficina de Eletrica. Entao no cadastro do usuario a especialidade em algum campo especificio adicione a selecao de qual ofiicna ele pode ver. isso vale para os demais usuarios, na tela do cadastro eu possa definir qual oficina ele pode ver e quais janelas, por exemplo, um mantenedor de ELETRONICA pode ver as panes de eletrica mas os vencimentos e inventario apenas da eletronica. 

TRÉPLICA: De acordo, com um acréscimo: separar **atuar** de **só consultar**. Hoje, quem vê uma pane pode concluí-la, em qualquer perfil. Sem essa diferença, o Mantenedor da Eletrônica que vê as panes da Elétrica também poderia fechá-las. No seu exemplo, o cadastro ficaria assim:

```
Especialidade:   BET
Atua em:         [x] Eletrônica   [ ] Elétrica
Só consulta
  na Elétrica:   [x] Panes        [ ] Inspeções   [ ] Inventário
                 [ ] Vencimentos  [ ] Pedidos     [ ] Ciência
```

O Inspetor que julga as duas teria as duas marcadas em "Atua em", e o Administrador continua com acesso a tudo. Frota, Calendário e Efetivo ficam abertos a todos, e o Dashboard segue o que estiver marcado.

Seu pedido original fechava tudo para o Mantenedor. Por isso, toda conta nova começa só com a própria oficina, e a exceção é você quem marca. A trava fica no servidor: sem a marcação, o registro não abre nem pelo endereço. Concorda com essa separação entre atuar e só consultar?

SUA DECISÃO: Por padrao, todos os usuarios de uma especialidade so atuam na sua especialidade e NAO podem consultar a outra (os checkbox ficam desmarcados por padrao) a medida que os usuarios forem ganhando familiaridade com o sistema eu posso ir habilitando permicoes de atuacao e consulta tanto para os inspetores como para os mantenedores. 

FECHADO: tudo vem desmarcado por padrão, e você libera aos poucos, para Inspetores e Mantenedores. A especialidade vira uma lista e já sugere a oficina no cadastro. Os Encarregados de hoje começam com as duas marcadas.

**3. Mantenedor nas duas oficinas.** Algum Mantenedor trabalha nas duas, ou ajuda a outra com frequência?

Sugestão: cada um fica em uma só oficina e só recebe serviço dela.

RESPOSTA: conforme resposta do item 2. cada mantenedor trabalha na sua oficina mas podem haver panes em conjunto, 

TRÉPLICA: De acordo. A pane em conjunto (item 8) aparece para as duas oficinas e aceita responsáveis das duas, sem precisar liberar nada no cadastro. O sistema já aceita mais de um responsável por pane.

**4. Militar que muda de oficina.** Ele passa a ver só a nova. E as panes abertas no nome dele?

Sugestão: continuam na oficina antiga, e o Encarregado escolhe outro responsável.

RESPOSTA: nao costuma haver migracao de oficinas devido a formacao tecnica,  mas para a exceçao o encarregado pode designar outro mantenedor

TRÉPLICA: De acordo. A troca de oficina no cadastro vale na hora. As panes ficam na oficina, e o Encarregado dela designa outro Mantenedor, como já faz hoje.

**5. Quem o Mantenedor vê no Efetivo e no Calendário.** Além dos colegas de oficina, ele vê o Encarregado, o Inspetor e o Administrador, com férias e serviços?

Sugestão: sim, quem responde pelas duas oficinas aparece para todos.

RESPOSTA: as indisponibilidades de servico, ferias consulta podem aparecer para todos, 

TRÉPLICA: De acordo. Férias e serviço já aparecem para todos, dizendo de quem são. "Consulta" hoje é sigilosa: os colegas veem só "Particular", sem saber de quem é. Para mostrar, basta mudar o tipo para público em Configurações, sem mexer no programa. Eu deixaria sigilosa, por ser em geral assunto de saúde.

A lista do Efetivo também fica aberta a todos, com a oficina ao lado do nome. É mais do que o pedido original previa; se preferir fechar, me avise. As previsões de inspeção e os vencimentos, que aparecem no mesmo Calendário, seguem o acesso de cada um.

**6. Outra oficina no futuro.** Existe chance de entrar uma terceira?

Sugestão: fazer só para duas. Uma terceira caberia depois no mesmo campo, sem refazer o banco.

RESPOSTA:  Se o projeto provar seu valor apos o periodo de 1 ano de uso operacional,  posso considerar expandir para outras oficinas (motores; Celula; Hidraulica). na janela de cadastro do usuario, quando o militar for designado como encarregado, deve ser possivel selecionar de qual oficina. geralmente cada oficina possui um encarregado e cada encarregado é de apenas uma oficina, a situacao de eletronica e eletrica compartilhando o encarregado é algo atipico e temporario. 

TRÉPLICA: Isso muda minha sugestão. Em vez de duas opções fixas, a oficina vira um cadastro, com nome e sigla. Fazer assim agora custa bem menos do que refazer as etapas depois do primeiro ano. Preparo só a estrutura e não construo nada das outras oficinas antes da hora.

No cadastro do Encarregado você escolhe a oficina, como pediu. Hoje marca as duas; quando a Elétrica tiver Encarregado próprio, desmarca.

### Panes

**7. Numeração.** Uma sequência só para as duas oficinas, como hoje (001/26), ou uma para cada?

Sugestão: uma só. Nenhum código atual muda, mas cada oficina verá saltos na sequência.

RESPOSTA: o codigo pode mudar para NNN/OFICINA/ANO exemplo 001/BET/27

TRÉPLICA: De acordo. Entendi que cada oficina tem a própria sequência, que recomeça a cada ano: 001/BET/27 e 001/BEI/27 podem existir juntas.

O código passa a ser gravado na abertura e não muda mais, mesmo que a pane troque de oficina. Hoje ele é recalculado a cada consulta, e uma troca mudaria o número das outras panes. As 12 atuais mantêm o número e ganham a sigla: 001/26 vira 001/BET/26.

**8. Defeito que envolve as duas.** Como registrar quando a mesma falha pede serviço da BET e da BEI?

Sugestão: uma pane em cada oficina, cada uma com seu responsável e sua conclusão.

RESPOSTA: Na abertura da pane eu tenho a opcao de definir de qual oficina ela é originalmente, se é de uma em especial ou se for de ambas, essa opcao pode ser ajustada no decorrer da pesquisa de pane, apos uma oficina realizar seus testes e constatar que ela nao eh a responsavel, a outra oficina assume  e quem resolver o problema no final fecha a pane.

TRÉPLICA: De acordo, e é melhor do que eu tinha sugerido: um defeito, uma pane, um histórico. Ficaria assim:

- **Ao abrir**, escolhe-se a oficina de origem, que entra no código, e marca-se a outra se for em conjunto.
- **Durante a pesquisa**, o botão "Mudar oficina" passa a pane para a outra ou para as duas. Ele pede uma frase com o que já foi testado e guarda quem mudou e quando.
- **Depois de passar a pane**, a oficina de origem continua podendo consultá-la, porque os testes dela estão ali.
- **Quem resolver fecha.** Nos totais, a pane em conjunto conta uma vez só.

**9. Defeito da outra oficina.** Um Mantenedor da BET encontra um problema que é da BEI. O que ele faz no sistema?

Sugestão: avisa o Encarregado, que abre a pane na oficina certa. A alternativa é ele mesmo abrir, sem poder ver a pane depois.

RESPOSTA: avisa o Encarregado da oficina correta, que abre a pane na oficina certa.

TRÉPLICA: De acordo, e não exige nada do sistema. Se o defeito envolver as duas oficinas, o próprio Mantenedor pode abrir a pane em conjunto.

**10. Pane na oficina errada.** Quem pode trocar a oficina de uma pane?

Sugestão: quem já edita panes hoje (Encarregado, Inspetor e Administrador) e vê as duas oficinas. O código não muda, e o responsável anterior sai da pane.

RESPOSTA: quem já edita panes hoje (Encarregado, Inspetor e Administrador) e vê as duas oficinas.

TRÉPLICA: De acordo quanto aos perfis, com um ajuste no final. Quando cada oficina tiver o seu Encarregado (item 6), quase ninguém verá as duas, e a pane ficaria presa. A regra passa a ser: o Encarregado ou o Inspetor da oficina que está com a pane, e o Administrador. Para quem responde pelas duas, como hoje, dá no mesmo.

### Aeronaves

**11. Aviso ao Mantenedor.** Uma aeronave pode estar indisponível só por causa da outra oficina, e a lista de panes dele aparecerá vazia. O que mostrar?

Sugestão: só a frase "Há pendência em outra oficina", sem detalhes.

RESPOSTA: só a frase "Há pendência em outra oficina", sem detalhes; para o encarregado ela pode continuar como indisponivel 

TRÉPLICA: De acordo. A frase aparece para quem não tem acesso à outra oficina, qualquer que seja o perfil. Para o Encarregado das duas, fica só "Indisponível". Quando houver um Encarregado por oficina, ele também verá a frase.

**12. Frota do Encarregado.** Quer ver, ao lado da situação da aeronave, qual oficina tem pane ou inspeção aberta?

Sugestão: sim, com as etiquetas BET e BEI.

RESPOSTA:  Nao entendi essa proposta. detalhe mais e qual a utilidade dela.

TRÉPLICA: A Frota mostra que a aeronave está indisponível. Com duas oficinas, isso não diz qual delas está com a pane, e seria preciso abrir as panes de cada aeronave para descobrir. A ideia é pôr a resposta na mesma linha:

```
Aeronave 1   INDISPONÍVEL   BET         só a Eletrônica tem pane aberta
Aeronave 2   INDISPONÍVEL   BEI         só a Elétrica tem pane aberta
Aeronave 3   INDISPONÍVEL   BET  BEI    as duas têm
```

A utilidade é saber, numa olhada, qual equipe acionar em cada aeronave. Só apareceria para quem vê as duas oficinas. Recomendo fazer, porque é pequeno; se a lista de panes já resolve para você, fica de fora e nada se perde. Quer que eu inclua?

SUA DECISÃO: sim pode usar essa ideia com a sigla BET e BEI no formato Pill shaped tags

FECHADO: entra na Frota, com etiquetas BET e BEI em formato pill. Como "Indisponível" já é uma pill amarela, as das oficinas terão só contorno, o que você aceitou no chat.

### Inspeções

**13. Uma por oficina ou uma só.** Quando a aeronave entra em inspeção, cada oficina tem a sua, ou é uma única com tarefas das duas?

Sugestão: uma para cada, com tarefas e encerramento próprios. A aeronave só sai de INSPEÇÃO quando as duas terminarem.

RESPOSTA: Cada inspecao é unica e possui tarefa de diversas oficinas incluindo as duas; eu quero manter assim, e cada tarefa seja visivel apenas a oficina responsavel; porem preciso ajustar a questao do inspetor pois o inspetor de eletronica faz o delineamento e liberacao das tarefas de eletronica e o inspetor de eletrica delinea e libera as tarefas de eletrica. ainda vou precisar decidir a melhor forma de abortar ese problema.

TRÉPLICA: De acordo: a inspeção fica única, e minha sugestão de uma para cada oficina cai. Para a questão do Inspetor, proponho dar a cada oficina uma **parte** dentro da mesma inspeção:

1. Quem abre escolhe a aeronave, os tipos e as oficinas que participam.
2. O Inspetor de cada oficina delineia a parte dela: confere as tarefas e acrescenta as que faltam.
3. Cada Mantenedor vê e executa só as tarefas da própria oficina.
4. O Inspetor de cada oficina libera a parte dela, quando não houver tarefa obrigatória pendente.
5. Com todas as partes liberadas, a inspeção se encerra e a aeronave sai de INSPEÇÃO. Enquanto faltar uma, a outra oficina vê só a frase do item 11.

Quem delineia e libera cada parte vem do campo "Atua em", do cadastro (item 2). Assim você não precisa decidir agora como dividir os Inspetores: se cada um cuidar da sua oficina, marque uma; se um só cuidar das duas, marque as duas. O Encarregado continua podendo fazer o mesmo na oficina dele, como hoje.

Faltam duas respostas. Esse modelo de partes resolve a questão do Inspetor? E a liberação é da parte inteira, como no checklist de liberação da Eletrônica, ou tarefa por tarefa? Recomendo a parte inteira.

SUA DECISÃO: quando uma aeronave entrar em inspeção, essa inspecao sera visualizada por ambas as oficinas (e por as demais oficinas que por ventura possam existir) mas as tarefas so estarao visiveis para a oficina correspondente, se por ventura nao existir nenhuma  tarefa para a oficina, aparece a mensagem avisando que nao existem cartoes a serem cumpridos pela respectiva especialidade. 

FECHADO, com o que você explicou no chat: o delineamento é contínuo, então não vira etapa nem status. Os cartões de todas as oficinas são cadastrados por tipo de inspeção em Configurações e entram sozinhos na abertura. Cartões extras podem ser acrescentados enquanto a inspeção estiver aberta. Quem não tem nada a cumprir lê "Sem cartões abertos", e o aviso das mudanças à mão de obra fica com o Encarregado e o Inspetor.

FECHADO: quem encerra a inspeção, decidido no chat. Cada oficina participante tem um botão **Finalizar** no cabeçalho:

- Quem aperta é o Encarregado ou o Inspetor da oficina, ou o Administrador, com os cartões obrigatórios dela concluídos ou marcados como N/A.
- Um popup pede a confirmação e avisa se há cartão opcional em aberto, qual oficina ainda falta ou se aquela é a última.
- Quando a última finaliza, a inspeção se encerra e a aeronave fica Disponível, ou Indisponível se ainda houver pane aberta.
- Um cartão extra, com a inspeção ainda aberta, desfaz a liberação daquela oficina.
- Não haverá cartão próprio do Encarregado: a tela de Ciência já lista os cartões concluídos para o apontamento no SILOMS.

**14. Abertura.** As duas oficinas entram sempre juntas, ou às vezes só uma?

Sugestão: escolher BET, BEI ou Ambas ao abrir. "Ambas" cria as duas de uma vez.

RESPOSTA: escolher BET, BEI ou Ambas ao abrir. "Ambas" cria as duas de uma vez. Pode ser que existam alguma inspecao especifica de uma oficina entao e melhor poder abrir inspecao especifica para cada um ou ambas. 

TRÉPLICA: De acordo, ajustando ao item 13: "Ambas" abre uma inspeção só, com as duas partes, e não duas inspeções. A específica de uma oficina continua possível. Se a outra precisar entrar depois, a parte dela é incluída na mesma inspeção.

**15. Tipos e duração.** A BEI usa os mesmos 16 tipos (Y a 4Y, A a 5A, C a 3C, ARMAZ, ESP, PMAINT e PPANE), com a mesma duração?

Sugestão: a mesma lista para as duas. A previsão já pode ser ajustada a cada abertura.

RESPOSTA: a lista foi criada especificamente para eletronica, eletrica usa a mesma base de inspecoes (16 tipos) porem pode existir outras extras que seram acrecidas ao decorrer do rpojeto.

TRÉPLICA: De acordo. Os 16 valem para as duas, e os extras são cadastrados em Configurações, sem mexer no programa.

**16. Tarefas.** As 20 do catálogo são as da carga de exemplo, como óleo, pneus e assento ejetável. A BET usa mesmo essas? Existe a lista real de cada oficina?

Sugestão: trocar os exemplos pelas listas reais. Sem elas, as quatro "Elétrica" vão para a BEI e as outras 16 ficam na BET.

RESPOSTA: trocar os exemplos pelas listas reais. que sera feita numa versao futura do projeto. 

TRÉPLICA: De acordo. Preparo a separação por oficina com os exemplos de hoje, e as listas reais entram quando você as tiver, pela tela de Configurações ou por planilha.

Há uma consequência: a Elétrica só aproveita as inspeções depois de ter a lista e o checklist dela. As duas coisas precisam estar prontas até a entrada dela, na etapa 8.

**17. Checklist da BEI.** Existe em papel ou PDF? Preciso dos itens, do título e de quem assina.

Sugestão: deixar fixo no sistema, como o da Eletrônica. Uma tela para editar só compensa se ele mudar com frequência.

RESPOSTA: existe checklist de eletrica diferente, que sera confeccionado durante o projeto.

TRÉPLICA: De acordo. Cada oficina terá o próprio checklist, e o da Eletrônica não muda. Até o da Elétrica ficar pronto, o botão não aparece para ela. A Eletrônica tem dois modelos, o de delineamento e o de liberação, e o sistema imprime só o primeiro. Quando preparar o da Elétrica, me diga se também serão dois.

**18. PDF da Ordem de Inspeção.** Hoje ele traz o inventário e os vencimentos da aeronave inteira. Com duas oficinas, sai só a parte de uma ou tudo?

Sugestão: só a parte da oficina daquela inspeção.

RESPOSTA: cada oficina vai ter sua propria ordem de inspecao, com seus itens de inventario e seus vencimentos especificos.

TRÉPLICA: De acordo. A mesma inspeção gera uma Ordem para cada oficina, com as tarefas, os vencimentos e o inventário dela. A da Eletrônica sai como hoje.

### Equipamentos e vencimentos

**19. P/N de hoje.** Os 26 são todos da BET? ADF, AFDC, AMPMIC, ARTU, ASP, BEACON, CHVC, CMFD, DME, DVR, EGIR, ELT, GPS STAND-ALONE, MDP, PA CONTROL, PDU, PIC/NAV, PSU, STICKGRIP, STORMSCOPE, TDR, UFCP, VADR, VOR, VUHF-1 e VUHF-2.

Sugestão: todos ficam na BET, menos os que você indicar.

RESPOSTA: todos ficam na BET, menos os que você indicar.

TRÉPLICA: Entendi como "de acordo": os 26 ficam na Eletrônica. Quem indica as exceções é você, porque o sistema não guarda essa informação. Como a Elétrica também cuida de instrumentos (item 1), vale pedir a alguém dela que olhe a lista antes da etapa 3. Se algum mudar depois, basta editar o P/N: posições, itens e vencimentos vão junto.

**20. P/N das duas.** Algum P/N é controlado pelas duas oficinas?

Sugestão: supor que não, com cada P/N em uma só. Se houver, preciso saber antes da etapa 3, porque muda o desenho do banco.

RESPOSTA: supor que não, com cada P/N em uma só.

TRÉPLICA: De acordo. Se um P/N interessar às duas, a outra oficina pode receber consulta ao Inventário (item 2), sem mudar o banco.

**21. Horas de voo, ciclos e dias.** Hoje todo vencimento conta em meses. A BEI controla algo por horas, ciclos ou dias?

Sugestão: começar só com meses. Horas e ciclos estão no roadmap para a v4.0; se a BEI depender deles, viram uma etapa a mais.

RESPOSTA: eletronica trabalha so com contrtoles por calendario, proem eletrica possui alguns controles por horas de voo; que serao detalhados mais a frente pois preciso definir como controlar esses itens ja que nao tenho acesso ao horimetro das aeronaves em tempo real, talvez eu tenho que atualizar semanalmente cada aeronave, de toda forma seria itneressante acrecentar esses campos (ciclo e horas) a tabela das aeronaves.

TRÉPLICA: A tabela das aeronaves já tem horas de voo e a data da última atualização; só não existe tela para preencher. Falta criar o campo de ciclos. Proponho duas partes:

- **Na etapa 3:** o campo de ciclos e uma tela única com a frota toda, para lançar horas e ciclos uma vez por semana, sem abrir aeronave por aeronave. A data do último lançamento fica visível ao lado.
- **Depois, em etapa própria:** o vencimento por horas e ciclos, quando você definir as regras. Como o número pode estar até uma semana atrasado, o aviso vai precisar de folga para cobrir isso.

Duas perguntas. O que conta como ciclo na Elétrica: pouso, partida do motor ou outra coisa? E o SILOMS mostra horas e ciclos por aeronave? Se ele exportar em planilha, o lançamento semanal pode vir dela.

SUA DECISÃO:  ainda nao tenho essa informacao, os detalhes da operacao de eletrica ainda nao sao plenamente conhecidas, deixe essa questao para ser definido a posteriori, mas deixe preparado um possivel controle por horas de voo da aeronave (preenchidas manualmente) 

FECHADO: preparo o lançamento manual das horas de voo, com a frota toda em uma tela e o histórico de cada lançamento. Ciclos e vencimento por horas ficam para quando você tiver as regras.

**22. Controles próprios da BEI.** Ela tem algum que o sistema não faz, como carga e teste de capacidade de baterias?

Sugestão: a BEI entra com o que já existe, e o que faltar vira outra proposta.

RESPOSTA: Eletrica tem seus controles prorios acho que controlam atraves de um quadro-branco, que ainda nao me inteirei compeltamente. 

TRÉPLICA: Isso não segura a construção, mas segura a entrada dos equipamentos da Elétrica. Um bom começo é uma foto do quadro-branco, guardada fora da pasta do projeto, e cinco informações por controle: item, S/N, intervalo, última execução e quem faz. Com isso eu separo o que já cabe no sistema do que precisa ser criado.

**23. Itens sem número de série.** O sistema exige S/N em todo item. A BEI precisa controlar algo que não tem?

Sugestão: trazer só o que tem S/N.

RESPOSTA: sim, controles sempre possui um SN para identifiar o item

TRÉPLICA: De acordo. Nada muda: o S/N continua obrigatório.

**24. Tipos de controle e avisos.** Os cinco tipos (CRI, DWL, RBA, TBO e TLV) e os avisos (30 dias antes do vencimento e 7 antes do fim da prorrogação) servem para a BEI?

Sugestão: iguais para as duas. Um tipo novo pode ser cadastrado em Configurações.

RESPOSTA:  podem existir outros tipos, acrecente na tabela de criacao do controle qual a antecedencia do aviso. 

TRÉPLICA: De acordo. A antecedência vira um campo no cadastro do tipo de controle, em dias, e pode ser editada depois. Os cinco de hoje ficam com 30, então nada muda na Eletrônica. O aviso de 7 dias da prorrogação continua igual para todos. Isso não depende das oficinas e pode ser feito antes, se você quiser.

**25. Planilha do SILOMS.** A planilha da aeronave traz os itens das duas oficinas, ou a BEI baixa outra?

Sugestão: supor uma só, e cada oficina confere a própria parte. Uma planilha real, guardada fora da pasta do projeto, tira a dúvida.

RESPOSTA: acredito que á planilha do siloms tras todo inventario da aeronave de ambas as oficinas.

TRÉPLICA: Ótimo, então continua uma planilha por aeronave. O sistema procura nela só o que está cadastrado e ignora o resto, e cada oficina confere a própria parte. Falta confirmar com uma planilha real. Até lá, a carga inicial não deve ser feita no banco definitivo, como já está no roteiro das correções.

### Pedidos, ciência e publicações

**26. Pedido das duas.** Um mesmo número de pedido pode ter material da BET e da BEI?

Sugestão: supor que não. Cada pedido é de uma oficina, e o número continua sem repetir.

RESPOSTA: nao, cada numero de pedido é unico, oque define o destino é o PN do item, se for item de uso comum e geral (como abracadeira plastica ou fita isolante) vou designar o destino do item nas observacoes. 

TRÉPLICA: Fechado pelo chat. O P/N conhecido preenche a oficina sozinho. Se ele não for conhecido, a pessoa escolhe a oficina ou deixa em branco, porque o campo é opcional. A observação continua livre para os detalhes. O pedido em branco aparece para as duas oficinas, com a etiqueta "Sem oficina", para não se perder.

**27. Lançamento no SILOMS.** Quem transcreve o que a BEI fizer: o Encarregado, como hoje, ou alguém da BEI?

Sugestão (atualizada): o Encarregado de cada oficina. Enquanto for um só, ele dá ciência nas duas, com a lista separada por oficina. Hoje só ele e o Administrador dão ciência.

RESPOSTA: o Encarregado de cada oficina.

TRÉPLICA: De acordo. Na pane em conjunto, só o Encarregado da oficina que fechou dá ciência, como você confirmou no chat. O Administrador continua podendo, como hoje. Se quem fechar atuar nas duas, o sistema pergunta por qual oficina a pane foi resolvida. Nas inspeções a ciência já é por tarefa, então cada Encarregado transcreve as da oficina dele.

**28. Manuais e publicações avulsas.** As duas oficinas veem tudo?

Sugestão: sim, porque são material de consulta, e não a rotina de uma oficina.

RESPOSTA: sim, porque são material de consulta, e não a rotina de uma oficina.

TRÉPLICA: De acordo. Nada muda.

### Telas

**29. Visão do Encarregado.** Minha proposta junta suas duas ideias: as duas oficinas na mesma tela e um seletor "Ambas, BET, BEI" na barra superior. A cada login ele volta para "Ambas" ou guarda a última escolha?

Sugestão: voltar para "Ambas", para nenhuma oficina ficar escondida por esquecimento.

RESPOSTA: quero que fique um seletor "Ambas, BET, BEI" mas a AMBAS fica selecionado por padrao podendo ser mudado durante o uso, mas no proximo login ele volta como ambos

TRÉPLICA: De acordo. A escolha vale enquanto a pessoa estiver logada e volta para "Ambas" no próximo login.

**30. Cores.** Fundo verde e amarelo, como você pensou, ou etiqueta com faixa lateral nessas mesmas cores?

Sugestão: etiqueta com faixa. O fundo se confundiria com os status: verde já é disponível, e amarelo já é a vencer. Se entrarem outras oficinas (item 6), cada uma ganha a própria cor de etiqueta.

RESPOSTA:  aceito sua sugestao. 

TRÉPLICA: De acordo, somado ao item 12: a etiqueta é uma pill só com contorno, verde para BET e amarela para BEI, com a faixa lateral da mesma cor nas listas.

**31. Nomes.** O login e o cabeçalho dos PDFs dizem "ELETRÔNICA A-29". Que nome usar no login e na visão do Encarregado?

Sugestão: "MANUTENÇÃO A-29" nos dois. O Mantenedor vê o nome da oficina dele, e cada PDF leva o da oficina a que pertence.

RESPOSTA: aceito sua sugestao. 

TRÉPLICA: De acordo.

**32. Dashboard do Encarregado.** Um total com a parte de cada oficina, ou um quadro para cada?

Sugestão: o total com a parte de cada uma, nos mesmos cards de hoje.

RESPOSTA: aceito sua sugestao. 

TRÉPLICA: De acordo.

**33. Barra superior.** Já existe uma proposta, ainda não feita, de agrupar os ícones por perfil. Ela entra junto com o seletor?

Sugestão: não. O seletor vai na barra atual, e o agrupamento fica para depois.

RESPOSTA: não. O seletor vai na barra atual, e o agrupamento fica para depois.

TRÉPLICA: De acordo.

### Entrada da BEI

**34. Onde a BEI vai usar.** Hoje o sistema só abre no computador em que está instalado. A BEI vai usar esse mesmo, outro da rede ou só quando houver servidor?

Sugestão (atualizada): decidir até o fim da etapa 2, quando a Elétrica já poderia começar pelas panes. A construção não depende disso.

RESPOSTA: a versao final do projeto vai ser em um VPS privado acessivel por ambas as oficinas.

TRÉPLICA: Entendido, com o que você completou no chat: o servidor entra no ar só com a Eletrônica, para um período de testes, e o banco e o back-end já ficam prontos para a Elétrica. Por isso as etapas 1 a 6 vêm antes do servidor, e a Elétrica fica cadastrada, mas inativa. Quando chegar a vez dela, basta carregar os dados, criar as contas e ativar.

Antes de contratar, confirme com a sua chefia se os dados da frota podem ficar em um servidor contratado.

**35. Quem passa os dados.** Quem da BEI fornece efetivo, P/N, posições, S/N e periodicidades, e depois confere? Onde isso está hoje: planilha, papel ou só no SILOMS?

Sugestão: eu preparo uma planilha modelo, essa pessoa preenche, e a carga sai dela.

RESPOSTA: quero que voce preparo uma planilha modelo, eu vou designar alguem rpa preencher e a carga sai dela.

TRÉPLICA: Feito. O modelo é `docs/modelos_carga/modelo_inventario_controles.xlsx`, com as abas EQUIPAMENTOS (P/N), POSIÇÕES, INVENTÁRIO (S/N), TIPOS, CONTROLES e EFETIVO. A aba LEIA-ME explica a ordem, e a última coluna de cada aba diz se a linha está pronta ou o que corrigir. Não há campo de senha: o Administrador define cada uma ao criar a conta.

A cópia preenchida deve ficar fora da pasta do projeto, porque terá dados reais.

**36. Ponto de partida.** A BEI começa do zero ou traz o que está em andamento?

Sugestão (atualizada): lançar só as panes abertas no dia da entrada, sem histórico. A parte da Elétrica nas inspeções entra depois, com a lista de tarefas e o checklist dela.

RESPOSTA:  eles tem um arquivo DOCS salvo no computador, gere uma planilha do excel do modelo que voce quer para aceitar esses dados antigos, eu faco a carga do historico de panes do passado com elas todas solucionadas e entao comecamos sem panes abertas. 

TRÉPLICA: Feito. O modelo é `docs/modelos_carga/modelo_panes_antigas.xlsx`, com uma linha por pane: aeronave, ATA, descrição, datas de abertura e conclusão, solução e quem resolveu. Todas entram como resolvidas, com o código pelo ano de abertura (001/BEI/24), e a oficina começa sem panes abertas.

Se o arquivo DOCS tiver uma estrutura regular, posso passá-lo para a planilha, e alguém da Elétrica só confere.

**37. Últimas execuções.** Existe a data da última execução de cada controle da BEI? Sem ela, tudo aparece vencido.

Sugestão: carregar essas datas junto com os equipamentos.

RESPOSTA: eles tem o controle, junto com a planilha de inventario, crie uma ABA com nome de controles para o modelo de controles que voce quer importar, 

TRÉPLICA: Feito, na aba CONTROLES do modelo de inventário. Cada linha é um controle de um S/N: tipo, intervalo e data da última execução. A planilha calcula o próximo vencimento, para comparar com o controle que eles usam hoje.

Quem conta por horas de voo também já pode ser anotado ali, com as horas da aeronave na última execução. Essas linhas ficam guardadas até o controle por horas existir (item 21).

**38. Capítulos ATA.** Quais a BEI usa? Hoje existem 22, 23, 27, 31, 34, 42, 94 e 97, e não há tela para incluir outros.

Sugestão: uma lista só para as duas. Os novos entram na carga, sem tela, porque isso muda pouco.

RESPOSTA: use a numeracao de ATA conforme os documentos da pasta SAA29\var\manuais\acervo\AMM_PART1_1651 contudo no menu dropdown quando o usuario for selecionar, os 5 primeiros registros devem ser os que a oficina mais utilizou, com isso fica mais personalizado e pratico para cada oficina.

TRÉPLICA: De acordo, e a sua ideia é melhor do que a lista única que sugeri. O AMM Parte 1 tem 42 capítulos, do 21 ao 97, e todos entram para as duas oficinas. A lista abre com os cinco que a oficina mais usou, contados pelas panes dela, e os outros vêm em seguida, por número. O histórico do item 36 já dá esses cinco à Elétrica no primeiro dia.

Os oito capítulos de hoje continuam com o mesmo número, mas alguns mudam de nome. O 94, que o sistema chama de "HOTAS", no AMM é "Armamento".

**39. Registros de hoje.** Das 12 panes e 10 inspeções atuais, alguma é da BEI?

Sugestão: tudo vira BET, menos o que você indicar.

RESPOSTA: atualmente nao existe pane real aberta, apenas panes virtuais para testar o sistema, pode considerar todas como BET

TRÉPLICA: De acordo, tudo fica como BET. Como são registros de teste, sugiro apagá-los antes de o servidor entrar no ar, para a primeira pane real ser a 001. Isso só acontece com backup e a sua autorização, e não toca no inventário.

**40. Prazo e prioridade.** Há data para a BEI começar? O que ela precisa usar primeiro?

Sugestão (atualizada): panes primeiro, depois da etapa 2 e com o servidor no ar; inventário e vencimentos quando o levantamento terminar; e inspeções quando houver a lista de tarefas e o checklist da Elétrica.

RESPOSTA: PANES > VENCIMENTOS > as demais... na pratica o sistema incluindo BEI so vai ao ar no VPS quando todo sistema estiver pronto. mas vamos iniciar pelo backend deixando toda estrutura montada mesmo que nos primeiros 6 meses sejam so para uso de eletronica, 

TRÉPLICA: De acordo. A ordem é panes, vencimentos e as demais, sempre com o back-end primeiro. Os vencimentos dependem do P/N e do S/N, então o inventário vai junto com eles, na etapa 3. Tudo fica pronto antes do servidor.

**41. O que faltou perguntar.** Alguma regra, receio ou pedido que precise entrar no plano?

RESPOSTA: por enquanto nao, mas o plano esta em continuo desenvolvimento e ainda farei uma entrevista com o efetivo de Eletrica pra entender se existe alguma necessidade mais especifica deles.

TRÉPLICA: Combinado, o plano fica aberto. Para a entrevista com a Elétrica, estas perguntas são as que mais afetam a construção:

1. O que está no quadro-branco hoje, item por item?
2. Quais controles contam por horas de voo, e de quanto em quanto? Algum conta por ciclos ou por dias?
3. Existe controle que não é de um S/N, como o de uma ferramenta ou de uma bancada?
4. Quais cartões a oficina cumpre em cada tipo de inspeção, e quem delineia e libera?
5. Em que situações Elétrica e Eletrônica trabalham na mesma pane?
6. O que eles anotam hoje e nunca conseguem encontrar depois?

As respostas à 2 e à 3 são as mais urgentes, porque podem mudar o banco. Se der, faça a entrevista antes da etapa 3.
