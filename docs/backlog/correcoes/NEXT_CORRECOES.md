# NEXT das correções

> **Atualizado em:** 24/12/2026 · **Plano completo:** [`ROADMAP_CORRECOES.md`](ROADMAP_CORRECOES.md)

## 1. Onde estamos

| | |
|---|---|
| **Etapa atual** | 11 concluída. Próximas: 12 (hospedagem) e 13 (celular), adiadas |
| **Branch** | `development` |
| **Resolvidos** | 108 de 118. Em andamento: LC-106 |
| **Testes** | 1274 (1273 passam, 1 pulado) e mais 78 no Chrome |

## 2. Próximos passos

- [x] Decisão, correções e fechamento técnico da etapa 2.
- [x] Validação da etapa 2 pelo responsável, pelo roteiro do [roadmap](ROADMAP_CORRECOES.md).
- [x] Merge na `development`.
- [x] Decisões, correções e fechamento técnico da etapa 3.
- [x] Validação da etapa 3 pelo responsável.
- [x] Merge na `development`.
- [x] Decisões, correções e fechamento técnico da etapa 4.
- [x] Validação da etapa 4 pelo responsável.
- [x] Merge na `development`.
- [x] Decisões, correções e fechamento técnico da etapa 5.
- [x] Validação da etapa 5 pelo responsável.
- [x] Merge na `development`.
- [x] Decisão, correções e fechamento técnico da etapa 6.
- [x] Validação da etapa 6 pelo responsável.
- [x] Merge na `development`.
- [x] Decisões, correções e fechamento técnico da etapa 7.
- [x] Validação da etapa 7 pelo responsável.
- [x] Merge na `development`.
- [x] Decisões, correções e fechamento técnico da etapa 8.
- [x] Validação da etapa 8 pelo responsável.
- [x] Merge na `development`.
- [x] Correções e fechamento técnico da etapa 9.
- [x] Validação da etapa 9 pelo responsável.
- [x] Merge na `development`.
- [x] Plano da etapa 10, com testes de viabilidade: [`14_plano_incorporacao_manuais_a29.md`](../modulo_publicacoes/14_plano_incorporacao_manuais_a29.md).
- [x] Aprovação do plano e início da etapa 10.1.
- [x] Etapa 10.1: motor de leitura, busca, links e códigos de falha ([ADR-006](../../architecture/adr/006-modulo-manuais.md)).
- [x] Validação da etapa 10.1 pelo responsável.
- [x] Etapa 10.2: telas, em `/manuais`.
- [x] Validação da etapa 10.2 pelo responsável.
- [x] Etapa 10.3: favoritos, recentes e anotações por militar. Tem migration (`c7f3a1e84d62`).
- [x] Validação da etapa 10.3 pelo responsável.
- [x] Etapa 10.4: atualização dos manuais pelo navegador, com volta à revisão anterior e cópia no R2.
- [x] Validação da etapa 10.4 pelo responsável.
- [x] Etapa 10.5: procedimento do FIM na pane, link nas inspeções e publicações avulsas.
- [x] Etapa 10.6: retirada do módulo antigo. Tem migration (`b8e4d2c6a913`).
- [x] Validação das etapas 10.5 e 10.6 pelo responsável.
- [x] Merge da etapa 10 na `development`.
- [x] Correções da etapa 11: LC-98, LC-101, LC-103 a LC-105 e LC-115, encontrado nela.
- [x] [Revisão dos achados](../revisao_dos_achados_2026-12-23.md), com LC-116 e LC-117 corrigidos.
- [x] LC-118, da revisão: login pedido fora de hora ao trocar de página.
- [x] [SSM completado com a revisão anterior](../resolvidos/modulo_publicacoes/RV-07_ssm_completado_com_a_revisao_anterior.md) (RV-07) e [atualização pelo DVD, com edições antigas](../resolvidos/modulo_publicacoes/atualizacao_pelo_dvd_e_edicoes_antigas.md).
- [x] Validação da etapa 11 e das mudanças nos manuais pelo responsável, em 24/12/2026.
- [x] Merge na `development`.

## 3. Depende do responsável

- [ ] **PDFs do módulo antigo** (`var/publicacoes`): decidir o que fazer com a pasta. A [comparação](../modulo_publicacoes/14_plano_incorporacao_manuais_a29.md#comparação-com-os-pdfs-antigos) mostrou que faltavam 114 desenhos do SSM; 112 já foram copiados para o acervo novo ([RV-07](../revisao_dos_achados_2026-12-23.md)). **Não apagar** sem nova autorização.
- [ ] **Pasta `scratch/`:** decidir sobre a chave de acesso à VPS e os dois scripts de senha guardados nela, fora do Git.
- [ ] **Entre as etapas 10 e 11, ou antes, se possível:** trazer uma planilha real do SILOMS, guardada **fora da pasta do projeto**, para a [verificação em aberto](ROADMAP_CORRECOES.md#5-verificação-em-aberto-planilha-real-do-siloms).
- [x] **Etapa 11:** cópia dos manuais testada no R2 real, com a chave nova, em 23/12/2026.
- [ ] **Etapa 11 (LC-106):** chave nova do R2 criada e em uso. Falta apagar a antiga na Cloudflare e confirmar que nenhuma conta usa as três senhas que estavam nos documentos.
- [ ] **Antes do lançamento final (LC-106):** limpar o histórico do Git, mantido até lá por segurança. O passo a passo está em [`LC-106_credenciais_em_documentos.md`](../resolvidos/core_infra/LC-106_credenciais_em_documentos.md).

## 4. Registro das etapas

| Etapa | Início | Validação | Merge | Observação |
|:-:|:-:|:-:|:-:|---|
| 0 | 22/12/2026 | 22/12/2026 | 22/12/2026 | LC-07, LC-08 e LC-99 resolvidos; LC-106 termina na etapa 11. Conferência com SILOMS validada com planilha simulada |
| 1 | 22/12/2026 | 22/12/2026 | 22/12/2026 | 13 achados resolvidos. LC-14, LC-93 e LC-94 com a base pronta. Achados só do celular foram para a etapa 13 |
| 2 | 22/12/2026 | 22/12/2026 | 22/12/2026 | LC-27 a LC-31 e LC-100 resolvidos. LC-110 termina na etapa 6 |
| 3 | 22/12/2026 | 22/12/2026 | 22/12/2026 | LC-03, LC-33, LC-35 e LC-41 resolvidos |
| 4 | 22/12/2026 | 22/12/2026 | 22/12/2026 | 12 achados resolvidos, entre eles a carga por planilha (LC-04) |
| 5 | 22/12/2026 | 22/12/2026 | 22/12/2026 | 10 achados resolvidos, entre eles LC-02 (alta), a data retroativa e os vencimentos no Calendário |
| 6 | 22/12/2026 | 22/12/2026 | 22/12/2026 | 9 achados resolvidos e LC-37 com a lista de panes pronta. LC-113 encontrado, para a etapa 10 |
| 7 | 22/12/2026 | 23/12/2026 | 23/12/2026 | 9 achados de Inspeções resolvidos; LC-14, LC-37 e LC-108 encerrados. Tem migration (`d1f6b3c80a27`) |
| 8 | 23/12/2026 | 23/12/2026 | 23/12/2026 | 5 achados resolvidos. LC-114 encontrado, para a etapa 9. Tem migration (`e5a7c2f91b46`) |
| 9 | 23/12/2026 | 23/12/2026 | 23/12/2026 | LC-69 a LC-71 e LC-114 resolvidos; LC-93 encerrado. Tem duas migrations (`f2b8d4a63c57` e `a6c1e9d27b84`) |
| 10 | 23/12/2026 | 23/12/2026 | 23/12/2026 | `manuais-a29` incorporado e módulo antigo retirado; 19 achados resolvidos. LC-92 segue para a etapa 13. Tem duas migrations (`c7f3a1e84d62` e `b8e4d2c6a913`) |
| 11 | 23/12/2026 | 24/12/2026 | 24/12/2026 | LC-98, LC-101, LC-103 a LC-105, LC-115 a LC-118 e RV-07 resolvidos, com a atualização dos manuais pelo DVD. LC-106 depende do responsável |
