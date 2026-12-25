# Pendências das duas oficinas

O que apareceu durante a execução do [roadmap](ROADMAP_OFICINAS.md) e depende de decisão, de outra pessoa ou de um momento certo. Cada item diz o problema, o impacto e o que eu recomendo.

## 1. Entrevista com a Elétrica (antes da etapa 3)

**Problema.** O roadmap pedia uma conversa com a Elétrica antes de mexer nos vencimentos: quais P/N são dela, quais controles ela faz e se algum depende de horas de voo, de ciclos ou não tem número de série. Ela não aconteceu, e a etapa 3 foi feita com o que já estava decidido.

**Impacto.**
- Os 26 P/N ficaram todos com a BET. Nada muda na Eletrônica.
- O sistema controla vencimento por data. Controle por hora de voo ou por ciclo não cabe no banco de hoje e exigiria uma mudança nova.
- Item sem número de série precisa de um número provisório para entrar.

**Recomendação.** Fazer a conversa antes de carregar os dados da Elétrica (etapa 8), com a lista dos 26 P/N na mão. O que for dela troca de dono em Configurações, um por um, sem mexer no banco. Se aparecer controle por hora, tratar como melhoria à parte: as horas da frota já têm histórico e servem de base.

## 2. Conferência com uma planilha real do SILOMS

**Problema.** O roteiro de validação da etapa 3 pede uma planilha real, conferida com uma conta de cada oficina. Testei com planilhas montadas no formato conhecido.

**Impacto.** Se a planilha da Elétrica tiver outro formato, a conferência acusa e nada é gravado.

**Recomendação.** Conferir uma planilha real no banco de teste (`python -m scripts.oficinas.banco_teste`) antes de a Elétrica entrar.

## 3. Tarefas de inspeção e checklist da Elétrica

**Problema.** O catálogo só tem tarefas da Eletrônica, e o checklist em PDF é um modelo desenhado para ela. As tarefas e o checklist da Elétrica não existem.

**Impacto.** Uma inspeção aberta para as duas entra sem tarefas da BEI, e o Encarregado dela finaliza assim mesmo, com o aviso de que não havia nenhuma. A Ordem de Inspeção da BEI já sai. O botão do checklist dela só aparece quando o modelo existir.

**Recomendação.** Pedir à Elétrica a lista de tarefas por tipo de inspeção (Y, 2Y, A, C e outras) e o checklist que ela usa hoje em papel. As tarefas entram em Configurações. O checklist é uma função nova em `app/modules/inspecoes/pdf_service.py`, registrada em `CHECKLISTS`.

## 4. Quatro tarefas de exemplo marcadas como "Elétrica"

**Problema.** O catálogo do banco em uso tem quatro tarefas de exemplo com o sistema "Elétrica". O plano (item 16) diz que elas são da BEI. A migração deixou tudo com a BET, para nenhuma inspeção em andamento mudar de repente.

**Impacto.** Nenhum enquanto só a BET estiver ativa.

**Recomendação.** Ao ativar a Elétrica, trocar a oficina das quatro em Configurações, no catálogo de tarefas, ou desativá-las se forem só exemplo.

## 5. Servidor: limpeza, publicação e período de testes (7.2 a 7.4)

**Problema.** Não há servidor contratado, e a limpeza das panes e inspeções de teste mexe no banco em uso, o que só faço com a sua autorização.

**Impacto.** O código das correções LC-05, LC-17, LC-18 e LC-19 está pronto e testado aqui, mas ninguém o viu funcionar com o Docker, o nginx e o R2 de verdade. Este computador não tem Docker.

**Recomendação.** Quando contratar, seguir o [`ROTEIRO_SERVIDOR.md`](ROTEIRO_SERVIDOR.md). O ponto mais importante é levar o banco antes da primeira partida: a cópia que está no R2 é antiga.

## 6. Banco deste computador ainda no formato anterior

**Problema.** As cinco migrations das oficinas não foram aplicadas ao `saa29_local.db`. Ensaiei todas em uma cópia, com ida e volta.

**Impacto.** Nesta branch, o sistema não abre com o banco antigo.

**Recomendação.** Com o sistema fechado, copiar o arquivo do banco e rodar `python -m alembic upgrade head`. Para voltar à `development`, usar a cópia.
