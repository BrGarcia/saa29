# Revisão dos achados LC-01 a LC-115

> **Data:** 23/12/2026 · **Base:** branch `fix/etapa-11-limpeza`, commit `47f8687`
> **Regra desta revisão:** nada foi alterado no código, no banco nem nos outros documentos.
> **Depois da revisão, no mesmo dia:** RV-02 e RV-03 corrigidos como LC-116 e LC-117; RV-06 acrescentado.

## 1. Resultado

| Situação | Quantidade | Achados |
|---|:-:|---|
| Corrigido e conferido | 105 | Todos os demais |
| Em andamento, depende do responsável | 1 | LC-106 |
| Pendente, etapa 12 (hospedagem) | 4 | LC-05, LC-17, LC-18, LC-19 |
| Pendente, etapa 13 (celular) | 5 | LC-09, LC-56, LC-92, LC-95, LC-109 |

Nenhum achado marcado como resolvido voltou a apresentar o defeito original. A revisão encontrou cinco pontos novos, na seção 4.

## 2. Como foi conferido

- **Documentos:** os 105 resolvidos têm a marca no texto e registro em `resolvidos/`.
- **Testes:** 1.200 aprovados e 1 pulado, mais 76 no Chrome. `ruff`, `node --check` e `alembic check` sem erros.
- **Código:** leitura dos pontos citados nos achados.
- **Repetição do defeito,** pelo Chrome, em cópia do banco: LC-02 a LC-04, LC-11, LC-12, LC-15, LC-27, LC-29, LC-32 a LC-36, LC-39, LC-41, LC-43, LC-44, LC-50, LC-55, LC-60, LC-63, LC-64, LC-69, LC-72, LC-74, LC-75, LC-94, LC-111 e LC-114.
- **Texto digitado (LC-14):** marcas HTML gravadas nos campos livres apareceram só como texto em 16 páginas. A lista de publicações avulsas estava vazia: nela, a conferência foi só pela leitura do código.
- **CSP:** nenhum script inline, atributo `on*=`, `javascript:` ou `eval` no código próprio.
- **Banco local, em leitura:** íntegro, sem referência quebrada e sem número de série inventado.

**Limites:** os scripts aposentados (LC-07, LC-99 e LC-102) não foram executados; conferiu-se que a trava é a primeira instrução. A carga por planilha (LC-04) ainda não foi testada com um arquivo real do SILOMS.

## 3. Pendências já conhecidas

| Achado | Sev. | Situação atual |
|---|:-:|---|
| LC-106 | ALTA | Falta apagar a chave antiga na Cloudflare e confirmar que as três senhas não estão em uso. A limpeza do histórico do Git fica para antes do lançamento final |
| LC-05 | ALTA | Sem mudança no código. **Ver RV-01** |
| LC-17 | MÉDIA | `start.sh` ainda usa `APP_ENV` sem `export` e instala pacotes a cada partida |
| LC-18 | MÉDIA | O limitador e a auditoria ainda usam o IP da conexão, que pode ser o do proxy |
| LC-19 | MÉDIA | Ficou menor: o trabalho noturno de publicações saiu na etapa 10. As limpezas de sessões e de anexos e o backup no R2 ainda rodam em cada processo |
| LC-09 | MÉDIA | A prévia da foto no celular ainda usa `blob:` |
| LC-56 | MÉDIA | O celular ainda mostra a data original do item prorrogado |
| LC-92 | BAIXA | Mudou: a tela `mobile/publicacoes.html` não existe mais. O menu do celular abre `/manuais`, com o layout do computador |
| LC-95 | MÉDIA | Aeronave ESTOCADA ainda conta como "Disponível" no celular |
| LC-109 | MÉDIA | A instalação pelo celular ainda procura itens em `ESTOQUE`, e não há nenhum |

## 4. Pontos novos

### RV-01 · As chaves do R2 no `.env` tornam o LC-05 possível neste computador
- **Severidade:** ALTA, mas só se um dos comandos abaixo for executado.
- **Onde:** `scripts/maintenance/r2_manager.py` e `scripts/start.sh`, este pelo `docker-compose.yml`.
- **O que acontece:** o bucket guarda uma cópia antiga do banco (13 MB). `r2_manager.py restore` troca o banco local por ela, sem perguntar. `r2_manager.py backup` faz o contrário e substitui a cópia do R2. Iniciar pelo Docker restaura a cópia antiga no banco do contêiner.
- **Não afeta o uso normal:** `run_app.py` não chama esses comandos, e `STORAGE_BACKEND=local` mantém o backup automático desligado.
- **Até corrigir:** não executar `r2_manager.py restore` nem iniciar pelo Docker.
- **Sugestão:** corrigir junto com o LC-05: restaurar só sem banco local, e pedir confirmação no uso manual.

### RV-02 · Mensagens de Inspeções sem acento
- **✅ Resolvido (23/12/2026, etapa 11):** [LC-116](resolvidos/modulo_inspecoes/LC-116_mensagens_sem_acento.md).
- **Severidade:** BAIXA.
- **Onde:** `app/modules/inspecoes/service.py` (33 mensagens) e `router.py` (2).
- **Exemplo:** "Inspecoes concluidas ou canceladas nao podem ser editadas." O LC-71 corrigiu só o Calendário e o menu.

### RV-03 · Campo obrigatório só com espaços
- **✅ Resolvido (23/12/2026, etapa 11):** [LC-117](resolvidos/core_infra/LC-117_campo_so_com_espacos.md).
- **Severidade:** BAIXA.
- **Onde:** código e nome do tipo de inspeção, título de tarefa e nome e posto do militar.
- **O que acontece:** a API aceita. É o mesmo defeito do LC-50 (Inventário) e do LC-75 (Pedidos), já corrigido neles.

### RV-04 · Datas de inspeção sem fuso em dois pontos da API
- **Severidade:** BAIXA. Nenhuma tela é afetada hoje.
- **Onde:** `dashboard/service.py` devolve `data_fim_prevista` em UTC sem dizer o fuso, e nenhuma tela usa o campo. `inspecoes/service.py` lê como UTC a data recebida sem fuso; as telas sempre enviam o fuso.
- **Sugestão:** retirar o campo do Dashboard e usar `DataHoraEntrada` nas inspeções, como no Calendário.

### RV-05 · Links quebrados em documentos
- **Severidade:** BAIXA.
- **Onde:** nove links, em `adr/001-stack-tecnologica.md` (2), `adr/002-autenticacao-jwt.md` (1), `modulo_publicacoes/03_especificacao_tecnica.md` (1) e `modulo_publicacoes/esboco_processamento_publicacoes.md` (5).

### RV-06 · Login pedido sem necessidade ao trocar de página
- **Severidade:** MÉDIA. Encontrado ao repetir os testes do Chrome depois desta revisão. Já existia antes da etapa 11.
- **Onde:** `app/web/static/js/app.js`, em `tentarRefresh` e `apiFetch`.
- **O que acontece:** depois de 15 minutos o acesso vence, e a tela o renova sozinha. Se o militar clica em um link nesse instante, o navegador interrompe a renovação. A página entende como fim de sessão, apaga o usuário local e pede a saída, e aparece a tela de login. Com computador carregado, aconteceu em 8 de 36 tentativas ao seguir um link entre manuais. Nenhum dado gravado se perde.
- **Até corrigir:** entrar de novo leva à página pedida.
- **Sugestão, já testada em cópia (30 de 30):** falha de conexão não encerra a sessão, e a renovação termina mesmo com a troca de página (`keepalive`).

## 5. Sugestão de ordem

1. ~~RV-02 e RV-03 na etapa 11.~~ Feitos.
2. RV-06 na etapa 11, se aprovado.
3. RV-01 na etapa 12, com o LC-05.
4. RV-04 e RV-05 quando houver outra mudança nesses arquivos.
