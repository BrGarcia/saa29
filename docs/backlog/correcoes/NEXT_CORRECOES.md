# NEXT das correções

> **Atualizado em:** 29/12/2026 · **Plano completo:** [`ROADMAP_CORRECOES.md`](ROADMAP_CORRECOES.md)

## 1. Onde estamos

| | |
|---|---|
| **Etapa atual** | 12 (hospedagem) com o código pronto; falta validar em um servidor. A 13 (celular) foi validada e está na `development`; o LC-120 espera a validação e resta o LC-125 |
| **Branch** | `development` |
| **Resolvidos** | 123 de 125. O LC-120 está com o código pronto, à espera da validação, e falta o LC-125 |
| **Testes** | 1503 (1500 passam, 3 pulados) e mais 132 no Chrome, com 1 falha antiga no Mac (`test_apagar_e_desfazer_no_visualizador`) |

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

- [x] Correção dos cinco achados da etapa 13, na branch `fix/etapa-13-mobile`.
- [x] Etapa 13, pedidos de 28/12/2026: trocar equipamento pelo S/N (LC-121), manuais na pane (LC-122) e solução abaixo da descrição (LC-123).
- [x] Validação da etapa 13 pelo responsável, em 28/12/2026.
- [x] Merge na `development`.
- [x] LC-119, na branch `fix/lc-119-foto-do-celular`: foto de até 5 MB, comprimida no servidor.
- [x] LC-124, na mesma branch: tirar foto ou anexar da galeria.
- [x] Validação do LC-119 e do LC-124 pelo responsável, em 29/12/2026, no celular.
- [x] [Motivo e observação na Ciência](../resolvidos/modulo_encarregado/motivo_e_observacao.md), pedido de 29/12/2026, na branch `feature/ciencia-motivo-observacao`. Tem migration (`c5e8a1d7f324`).
- [x] Validação do motivo e da observação pelo responsável, em 29/12/2026.
- [x] Merge das duas branches na `development`.
- [x] LC-120, na branch `fix/lc-120-titulos-do-celular`: títulos e etiquetas legíveis no celular.
- [ ] Validação do LC-120 pelo responsável.
- [ ] **Próxima correção:** LC-125 (contraste dos avisos e dos botões azuis).

## 3. Depende do responsável

- [ ] **Cobrar do responsável (pedido dele em 28/12/2026):** Gerar PDF do SILOMS: lista de S/N para cada P/N cadastrado no inventário. Serve para carregar no SAA29 os S/N disponíveis, e a lista pode crescer aos poucos. Guardar **fora da pasta do projeto**.
- [ ] **Antes do uso real:** carregar os S/N reais em uma base limpa, para o histórico não começar com peças que nunca existiram ([`historico_por_sn.md`](../Melhorias%20Futuras/historico_por_sn.md)).
- [ ] **Conferir as telas `/m/` em um celular de verdade.** A validação da etapa 13 foi feita no computador.
- [ ] **PDFs do módulo antigo** (`var/publicacoes`): decidir o que fazer com a pasta. A [comparação](../modulo_publicacoes/14_plano_incorporacao_manuais_a29.md#comparação-com-os-pdfs-antigos) mostrou que faltavam 114 desenhos do SSM; 112 já foram copiados para o acervo novo ([RV-07](../revisao_dos_achados_2026-12-23.md)). **Não apagar** sem nova autorização.
- [x] **Pasta `scratch/`:** chave de acesso e dois scripts de senha da VPS antiga excluídos em 24/12/2026.
- [ ] **Planilha real do SILOMS (não impede o andamento):** quando houver oportunidade, trazer uma, guardada **fora da pasta do projeto**, para a [verificação em aberto](ROADMAP_CORRECOES.md#5-verificação-em-aberto-planilha-real-do-siloms).
- [x] **Etapa 11:** cópia dos manuais testada no R2 real, com a chave nova, em 23/12/2026.
- [x] **LC-106:** chave antiga do R2 excluída na Cloudflare pelo responsável, e nenhuma conta usa as três senhas que estavam nos documentos (24/12/2026).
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
| 12 | 24/12/2026 | 24/12/2026 | — | LC-05, LC-17, LC-18 e LC-19 resolvidos, na branch das oficinas. Validação no servidor: [`ROTEIRO_SERVIDOR.md`](../oficinas/ROTEIRO_SERVIDOR.md) |
| 13 | 28/12/2026 | 28/12/2026 | 28/12/2026 | LC-09, LC-56, LC-92, LC-95, LC-109 e LC-121 a LC-123 resolvidos. LC-119 e LC-124 validados em 29/12/2026. Falta o LC-120 |
