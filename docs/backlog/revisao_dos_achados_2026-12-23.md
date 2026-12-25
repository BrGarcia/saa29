# Revisão dos achados LC-01 a LC-115

> **Data:** 23/12/2026 · **Base:** branch `fix/etapa-11-limpeza`, commit `47f8687`
> **Regra desta revisão:** nada foi alterado no código, no banco nem nos outros documentos.
> **Depois da revisão, no mesmo dia:** RV-02 e RV-03 corrigidos como LC-116 e LC-117; RV-06 acrescentado. Em 24/12/2026, RV-06 corrigido como LC-118; RV-07 acrescentado e resolvido; LC-106 encerrado; RV-05 resolvido; RV-08 acrescentado e resolvido.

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
- **✅ Resolvido (24/12/2026, etapa 12):** restaurar por cima de um banco pede `--substituir` e guarda o anterior. [LC-05](resolvidos/core_infra/LC-05_restauracao_do_r2.md).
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
- **✅ Resolvido em 24/12/2026:** links corrigidos na atualização da documentação. Os que apontavam para arquivos já retirados viraram texto.
- **Severidade:** BAIXA.
- **Onde:** nove links, em `adr/001-stack-tecnologica.md` (2), `adr/002-autenticacao-jwt.md` (1), `modulo_publicacoes/03_especificacao_tecnica.md` (1) e `modulo_publicacoes/esboco_processamento_publicacoes.md` (5).

### RV-06 · Login pedido sem necessidade ao trocar de página
- **✅ Resolvido (24/12/2026, etapa 11):** [LC-118](resolvidos/core_infra/LC-118_login_fora_de_hora.md).
- **Severidade:** MÉDIA. Encontrado ao repetir os testes do Chrome depois desta revisão. Já existia antes da etapa 11.
- **Onde:** `app/web/static/js/app.js`, em `tentarRefresh` e `apiFetch`.
- **O que acontece:** depois de 15 minutos o acesso vence, e a tela o renova sozinha. Se o militar clica em um link nesse instante, o navegador interrompe a renovação. A página entende como fim de sessão, apaga o usuário local e pede a saída, e aparece a tela de login. Com computador carregado, aconteceu em 8 de 36 tentativas ao seguir um link entre manuais. Nenhum dado gravado se perde.
- **Até corrigir:** entrar de novo leva à página pedida.
- **Sugestão, já testada em cópia (30 de 30):** falha de conexão não encerra a sessão, e a renovação termina mesmo com a troca de página (`keepalive`).

### RV-07 · Faltam 114 desenhos no SSM do acervo novo
- **✅ Resolvido em 24/12/2026:** 112 completados com a revisão anterior, com aviso em cada um. Ver [registro](resolvidos/modulo_publicacoes/RV-07_ssm_completado_com_a_revisao_anterior.md). O texto abaixo descreve a situação encontrada.
- **Severidade:** ALTA. Encontrado em 24/12/2026, ao comparar `Program` e `Program_Operational` a pedido do responsável. Nada foi apagado nem copiado.
- **O que acontece:** o sumário do SSM 1748 (Rev. 13, de 17/06/2020) lista 205 desenhos, e só 91 têm PDF. Nenhum dos que faltam está marcado como eliminado. Em 45 esquemas falta tudo; nos outros, falta uma das versões.

| Efetividade | No sumário | Com PDF | Faltam |
|---|--:|--:|--:|
| Biposto | 78 | 13 | 65 |
| Monoposto | 77 | 73 | 4 |
| Todos e outras | 50 | 5 | 45 |

- **Origem:** os PDFs já faltavam em `Program/Data/Data-ALX`, a pasta da mídia de onde veio a Rev. 13. Não foi erro da cópia: os 5.669 PDFs dessa pasta estão todos no acervo novo.
- **Onde existem:** 112 dos 114 estão em `var/publicacoes`, tanto em `Program` como em `Program_Operational`, em **revisão anterior** (a de `Program` é de 2016). Os dois restantes são os 28-21-83 e 28-21-84, página 103.
- **Demais manuais:** sem falta nos dez cujo sumário permite conferir por código (AIPC, AMM I e II, CPM, FIM, NDT, SRM I e II, SWPM e WM), na conferência por código, sem contar página por página. Os demais só foram comparados pelo nome dos arquivos com as pastas antigas.
- **`var/publicacoes`:** não apagar sem nova autorização do responsável.
- **Desenhos que faltam** (código: páginas): 21-00-80: 102; 21-26-80: 101; 21-31-80: 101; 21-32-80: 102; 21-50-80: 101; 21-61-80: 101; 22-10-80: 102; 23-00-80: 1; 23-21-80: 2; 23-31-83: 2; 23-31-84: 2; 23-51-80: 2; 24-30-80: 102; 25-61-80: 1; 26-11-80: 102; 27-14-80: 1, 2, 101, 103; 27-24-80: 102; 27-50-80: 2; 27-53-80: 102; 27-60-80: 2; 27-63-80: 102; 28-21-83: 103; 28-21-84: 103; 28-21-85: 101; 28-21-86: 102; 28-22-83: 102; 28-22-84: 101; 28-26-83: 102; 28-26-84: 102; 28-41-80: 102; 28-44-80: 102; 28-45-80: 101; 29-10-80: 2; 29-30-80: 2; 30-32-80: 101; 30-41-80: 102; 30-61-80: 101; 31-12-80: 1; 31-21-80: 102; 31-31-80: 2; 31-42-80: 2; 31-51-80: 2; 32-00-80: 102; 32-10-80: 102; 32-20-80: 102; 32-30-80: 102; 32-34-80: 102; 32-41-80: 102; 32-44-80: 102; 32-60-80: 2; 32-61-80: 102; 33-11-80: 102; 33-12-80: 102; 33-15-80: 102; 33-31-80: 101; 33-41-80: 101; 33-42-80: 101; 33-43-80: 101; 33-45-80: 101; 33-47-80: 101; 33-48-80: 101; 33-49-80: 101; 34-00-80: 1; 34-15-80: 101; 34-23-80: 101; 34-24-80: 102; 34-32-80: 102; 34-44-80: 101; 34-45-80: 102; 34-51-80: 102; 34-52-80: 101; 34-53-80: 102; 34-56-80: 101; 35-10-80: 102; 36-00-80: 202; 36-11-80: 102; 36-21-80: 101; 42-00-80: 2; 42-21-80: 1; 42-31-80: 1; 42-32-80: 2; 56-31-80: 2; 61-00-80: 101; 61-20-80: 102; 71-61-80: 101; 73-22-80: 1; 73-30-80: 101; 74-00-80: 102; 76-12-80: 101; 76-20-80: 102; 77-10-80: 101; 77-20-80: 101; 79-20-80: 101; 79-20-81: 101, 102; 79-30-80: 101; 79-33-80: 102; 80-00-80: 102; 92-11-80: 102; 93-51-80: 1; 94-10-80: 102; 94-11-80: 102; 94-30-83: 101; 94-30-84: 101; 94-30-85: 101; 94-50-80: 101; 95-10-80: 102; 95-20-80: 102; 95-30-80: 102; 97-31-80: 2; 97-32-80: 1.

### RV-08 · Os testes gravam arquivos na pasta dos anexos reais
- **✅ Resolvido em 24/12/2026:** [RV-08](resolvidos/core_infra/RV-08_anexos_dos_testes.md). Os arquivos antigos continuam nas pastas, até o responsável autorizar a limpeza.
- **Severidade:** BAIXA. Encontrado em 24/12/2026, ao conferir a documentação. Nada foi apagado.
- **Onde:** `tests/conftest.py`, que usa o armazenamento local, mas não troca a pasta; vale o `UPLOAD_DIR` do `.env`.
- **O que acontece:** cada execução da suíte deixa arquivos de exemplo na pasta dos anexos. Neste computador ela é `uploads/`, com 470 arquivos, e só 3 pertencem a anexos do banco. O `var/uploads/` tem outros 710.
- **Impacto:** nenhum anexo real se perde. As pastas crescem, e apagar `uploads/` como se fosse sobra perderia os 3 verdadeiros.
- **Sugestão:** usar uma pasta temporária na suíte. Depois, conferir pelo banco quais arquivos são reais antes de limpar, com autorização do responsável.

## 5. Sugestão de ordem

1. ~~RV-02 e RV-03 na etapa 11.~~ Feitos.
2. ~~RV-06 na etapa 11.~~ Feito.
3. RV-01 na etapa 12, com o LC-05.
4. RV-04 quando houver outra mudança nesse arquivo. ~~RV-05 e RV-08.~~ Feitos.
