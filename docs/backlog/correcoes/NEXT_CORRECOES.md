# NEXT das correções

> **Atualizado em:** 22/12/2026 · **Plano completo:** [`ROADMAP_CORRECOES.md`](ROADMAP_CORRECOES.md)

## 1. Onde estamos

| | |
|---|---|
| **Etapa atual** | 0 · Preparação (corrigida, **aguardando validação**) |
| **Branch** | `fix/etapa-00-preparacao` |
| **Resolvidos** | 3 de 110 (LC-07, LC-08, LC-99). LC-106 em andamento |
| **Testes** | 841 (838 passam, 3 pulados) |

## 2. Próximos passos

- [x] Commit próprio da Conferência com SILOMS, na `development`.
- [x] Branch da etapa 0.
- [x] LC-08: backup do banco e temporários fora do versionamento.
- [x] LC-07 e LC-99: scripts movidos para `docs/legacy/scripts/`, com trava.
- [x] LC-106: credenciais mascaradas nos cinco documentos.
- [x] Suíte completa, `ruff` e documentos atualizados.
- [ ] Validação do responsável: telas principais e janela da Conferência com SILOMS, com planilha simulada.
- [ ] Merge na `development`. **Antes**, guardar fora do projeto `saa29_local.db.bak_20260512_180403`: a troca de branch e o merge apagam a cópia local desse arquivo.
- [ ] Decisões da etapa 1 (LC-12 e LC-97), listadas no roadmap.

## 3. Depende do responsável

- [ ] **Entre as etapas 10 e 11, ou já na etapa 4 se possível:** trazer uma planilha real do SILOMS, guardada **fora da pasta do projeto**, para a [verificação em aberto](ROADMAP_CORRECOES.md#5-verificação-em-aberto-planilha-real-do-siloms).
- [ ] **Etapa 11 (LC-106):** revogar as chaves do R2 e criar novas; confirmar que nenhuma conta usa as três senhas que estavam nos documentos.
- [ ] **Antes do lançamento final (LC-106):** limpar o histórico do Git, mantido até lá por segurança. O passo a passo está em [`LC-106_credenciais_em_documentos.md`](../resolvidos/core_infra/LC-106_credenciais_em_documentos.md).

## 4. Registro das etapas

| Etapa | Início | Validação | Merge | Observação |
|:-:|:-:|:-:|:-:|---|
| 0 | 22/12/2026 | | | LC-106 termina na etapa 11 |
