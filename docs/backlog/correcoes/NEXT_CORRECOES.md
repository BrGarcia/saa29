# NEXT das correções

> **Atualizado em:** 22/12/2026 · **Plano completo:** [`ROADMAP_CORRECOES.md`](ROADMAP_CORRECOES.md)

## 1. Onde estamos

| | |
|---|---|
| **Etapa atual** | 1 · Core e pontos que atravessam o sistema (aguardando decisões) |
| **Branch** | `fix/etapa-01-core`, a criar a partir da `development` |
| **Resolvidos** | 3 de 110 (LC-07, LC-08, LC-99). LC-106 em andamento |
| **Testes** | 841 (838 passam, 3 pulados) |

## 2. Próximos passos

- [ ] Decisões da etapa 1: LC-12 (tela `/docs`) e LC-97 (alcance do Service Worker).
- [ ] Criar a branch da etapa 1.
- [ ] LC-20: ligar as chaves estrangeiras nos testes. É o primeiro, porque pode revelar outros erros.
- [ ] Demais achados da etapa, na ordem do [roadmap](ROADMAP_CORRECOES.md).
- [ ] Suíte completa, `ruff`, CSP e documentos atualizados.
- [ ] Validação do responsável e merge na `development`.

## 3. Depende do responsável

- [ ] **Entre as etapas 10 e 11, ou já na etapa 4 se possível:** trazer uma planilha real do SILOMS, guardada **fora da pasta do projeto**, para a [verificação em aberto](ROADMAP_CORRECOES.md#5-verificação-em-aberto-planilha-real-do-siloms).
- [ ] **Etapa 11 (LC-106):** revogar as chaves do R2 e criar novas; confirmar que nenhuma conta usa as três senhas que estavam nos documentos.
- [ ] **Antes do lançamento final (LC-106):** limpar o histórico do Git, mantido até lá por segurança. O passo a passo está em [`LC-106_credenciais_em_documentos.md`](../resolvidos/core_infra/LC-106_credenciais_em_documentos.md).

## 4. Registro das etapas

| Etapa | Início | Validação | Merge | Observação |
|:-:|:-:|:-:|:-:|---|
| 0 | 22/12/2026 | 22/12/2026 | 22/12/2026 | LC-07, LC-08 e LC-99 resolvidos; LC-106 termina na etapa 11. Conferência com SILOMS validada com planilha simulada |
| 1 | | | | |
