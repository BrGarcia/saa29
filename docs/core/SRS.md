# SRS — Requisitos do SAA29

> **Sincronizado com o código em 24/12/2026** (versão 1.5.0).
> Requisitos atendidos com defeito trazem o código do achado, descrito em [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md).

## 1. Introdução

O SAA29 é um sistema web para controlar **panes, inspeções e vencimentos** da frota A-29. Efetivo, inventário, calendário, publicações, pedidos e ciência do encarregado apoiam esse núcleo.

É uma aplicação única (monólito), com páginas HTML, API JSON e banco SQLite, para uso de um esquadrão.

## 2. Perfis de usuário

Mantenedor, Encarregado, Inspetor e Administrador. As permissões estão em [`RBAC.md`](../architecture/RBAC.md).

## 3. Requisitos funcionais

### 3.1 Autenticação e usuários

- RF-01: permitir login com usuário e senha.
- RF-02: impedir acesso sem autenticação válida.
- RF-03: emitir access token e refresh token após o login.
- RF-04: renovar o acesso com refresh token válido, trocando-o a cada uso.
- RF-05: permitir logout com invalidação da sessão.
- RF-06: listar, criar, atualizar, desativar e restaurar usuários, conforme permissão.
- RF-07: permitir a troca da própria senha e a redefinição pelo Administrador.
- RF-08: bloquear temporariamente contas com falhas repetidas de login.

### 3.2 Aeronaves

- RF-09: listar aeronaves.
- RF-10: cadastrar aeronave.
- RF-11: consultar aeronave.
- RF-12: atualizar dados da aeronave.
- RF-13: ativar e inativar aeronave, com a situação recalculada ao reativar.

### 3.3 Panes

- RF-14: registrar pane vinculada a uma aeronave.
- RF-15: listar panes com filtros por texto, status, aeronave, data e exclusão.
- RF-16: consultar pane com anexos e responsáveis.
- RF-17: editar panes abertas.
- RF-18: concluir panes.
- RF-19: anexar imagens e PDFs.
- RF-19a: abrir a pane para uma oficina ou em conjunto, e mudá-la de oficina com o motivo.
- RF-20: listar, baixar e remover anexos, conforme permissão.
- RF-21: adicionar responsáveis.
- RF-22: excluir logicamente e restaurar panes.

### 3.4 Equipamentos e inventário

- RF-23: cadastrar modelos de equipamento (PN), com a oficina que controla cada um.
- RF-23a: lançar as horas de voo da frota, com data, autor e histórico.
- RF-24: cadastrar, inativar e reativar slots.
- RF-25: cadastrar itens físicos por modelo e número de série.
- RF-26: vincular tipos de controle a um modelo, com periodicidade.
- RF-27: criar os controles de vencimento do item conforme o seu modelo.
- RF-27a: definir, por tipo de controle, quantos dias antes do prazo avisar.
- RF-28: registrar execução de controle.
- RF-29: consultar controles por item.
- RF-30: instalar e remover itens.
- RF-31: consultar o inventário por aeronave.
- RF-32: consultar o histórico de movimentações.
- RF-33: ajustar o número de série real de um slot.

### 3.5 Interface

- RF-34 a RF-36: páginas para dashboard, panes, frota, efetivo e inventário.
- RF-37: informar na tela o resultado de cada operação.

### 3.6 Requisitos incorporados até a versão 1.5.0

- RF-38: importar inventário por planilha XLSX, com prévia e confirmação.
- RF-38a: conferir o inventário de uma aeronave com a planilha do SILOMS, sem gravar nada, com impressão.
- RF-39: registrar alterações de PNs, slots e itens em trilha de auditoria.
- RF-40: prorrogar vencimento com documento e motivo, e manter histórico de execuções.
- RF-41: abrir inspeção com um ou mais tipos, para uma ou mais oficinas, gerando as tarefas do catálogo de cada uma.
- RF-42: executar, acrescentar e reordenar tarefas; finalizar a parte de cada oficina ou cancelar a inspeção.
- RF-43: emitir em PDF a Ordem de Inspeção e o checklist de cada oficina.
- RF-44: manter calendário do efetivo, com proteção de eventos particulares, datas previstas de entrega e vencimentos.
- RF-45: resumir a situação da frota em um dashboard, com a parte de cada oficina.
- RF-46: consultar o acervo técnico por navegação e busca no conteúdo, e abrir os PDFs.
- RF-47: localizar o procedimento do FIM a partir da mensagem de falha.
- RF-48: cadastrar publicações avulsas com anexos e aplicabilidade.
- RF-49: atualizar os manuais pela tela, com comparação antes, volta à revisão anterior e consulta às edições antigas.
- RF-50: controlar pedidos de material, normais e de emergência, com a oficina definida pelo P/N.
- RF-51: permitir ao encarregado dar ciência das alterações recentes, por oficina.
- RF-52: oferecer interface móvel para a linha de voo.
- RF-53: exportar panes, inventário, inspeções e pedidos em CSV ou XLSX.
- RF-54: guardar favoritos, histórico e anotações dos manuais, por militar.

## 4. Requisitos não funcionais

- RNF-01: responder em menos de 2 segundos nas operações comuns.
- RNF-02: proteger o acesso com JWT, hash de senha, CSRF, limite de requisições e cabeçalhos de segurança.
- RNF-03: manter rastreabilidade com datas, autor, exclusão lógica e históricos.
- RNF-04: usar SQLite.
- RNF-05: ~~permitir PostgreSQL~~ **Revogado.** O SQLite é definitivo (RN-14 em `docs/ia/rules.ctx`).
- RNF-06: ser testável com banco isolado em memória.
- RNF-07: separar router, service, schema e model.
- RNF-08: guardar arquivos em disco local ou no Cloudflare R2.
- RNF-09: cumprir a CSP estrita, sem scripts inline, conforme [`CSP.md`](../methodology/CSP.md).

## 5. Regras de negócio

- RN-01: toda pane pertence a uma aeronave.
- RN-02: a pane nasce `ABERTA`.
- RN-03: descrição e sistema ATA só mudam com a pane `ABERTA`.
- RN-04: a conclusão preenche a data automaticamente.
- RN-05: descrição vazia vira `AGUARDANDO EDICAO`.
- RN-06: as operações administrativas seguem a matriz de permissões.
- RN-07: qualquer perfil atribui a pane a si ou a outro militar ativo que atue em uma das oficinas dela.
- RN-08: campos únicos definidos no banco não aceitam repetição.
- RN-09: a autenticação aceita o header `Authorization` e o cookie `saa29_token`.
- RN-10: o logout invalida o token atual.
- RN-11: um item pode ter vários controles, um por tipo.
- RN-12: associar controle a um modelo o propaga aos itens existentes.

A lista completa, com as regras de inspeções, calendário, publicações, pedidos e status da frota, está em [`rules.ctx`](../ia/rules.ctx). A numeração de lá **não** coincide com a deste documento a partir da RN-05.

## 6. Fora do escopo

- integração com sistemas externos de manutenção;
- aplicativo móvel nativo e gravação sem rede;
- autenticação federada;
- análise estatística de falhas (MTTR e MTBF), prevista no roadmap.
