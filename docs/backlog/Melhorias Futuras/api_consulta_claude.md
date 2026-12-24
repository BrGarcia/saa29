# API de consulta e conector para o Claude

> **Status:** planejado para a v2.0, não iniciado · **Origem:** pedido do responsável em 24/12/2026
> **Depende de:** hospedagem na VPS com HTTPS ([etapa 12](../correcoes/ROADMAP_CORRECOES.md)) para o uso no celular. As etapas 1 e 2 podem ser feitas e testadas em `localhost`.

## 1. Objetivo

Consultar o SAA29 pelo Claude, no computador ou no celular, sem entrar no site. O uso é **só para consulta**.

- **Disponibilidade da frota:** o chefe pergunta pelo WhatsApp, o militar repassa a pergunta ao Claude e recebe um texto curto para responder.
- **Manual de uma pane:** o mecânico avisa a pane na linha, o militar pede o manual ao Claude e recebe o PDF do procedimento.

A API não é exclusiva do Claude: outras ferramentas, como o Excel, podem usar as mesmas consultas.

## 2. Como funciona

```text
Claude (iPhone, site, linha de comando)      Outras ferramentas
              │                                     │
              ▼                                     │
     Conector (/mcp)                                │
              │            chave de acesso          │
              └──────────────────┬──────────────────┘
                                 ▼
              API de consulta (/api/v1/consulta), só leitura
                                 ▼
              Módulos atuais: frota, panes, vencimentos,
              inspeções, inventário, pedidos e manuais
```

- **API de consulta:** rotas novas, só `GET`, que reaproveitam os serviços dos módulos. As regras de cálculo não são repetidas.
- **Conector:** traduz a API para o MCP, o protocolo que o Claude usa para falar com outros sistemas. Fica no próprio SAA29.
- **Claude:** interpreta a pergunta, escolhe as consultas e escreve a resposta. O SAA29 não chama a API da Anthropic, e o uso sai da assinatura de quem pergunta.

Os endereços são propostas e podem mudar na implementação.

## 3. Decisões

### Tomadas pelo responsável em 24/12/2026

- O acesso é pela **API do SAA29 hospedado na VPS**. O computador pessoal não ficará ligado para isso.
- A autenticação é por **chave de API vinculada ao login** do militar.
- O uso é basicamente para consultas.
- Há **autorização para enviar os manuais** ao Claude, isto é, à Anthropic.

### Sugeridas, a confirmar antes de iniciar

- Validade de **1 hora** para o link do PDF (seção 6).
- **Nomes de militares fora** das respostas.
- Cada militar cria e cancela a própria chave, no menu do seu usuário.

## 4. Chave de acesso

- Tem um nome dado pelo militar, como "Claude", e aparece inteira **uma única vez**, ao ser criada.
- O banco guarda só o resumo criptográfico (hash), a data de criação e a do último uso. Exige migration.
- Vale até ser cancelada e deixa de funcionar se o usuário for desativado.
- Enxerga o que o militar enxerga, mas só é aceita na API de consulta e no conector. **Nas demais rotas do sistema ela é recusada**, para não permitir nenhuma gravação.
- Vai no cabeçalho `Authorization: Bearer`, nunca no endereço.
- Tem limite de consultas por minuto, contado por chave.

## 5. Consultas previstas

| Consulta | Responde |
|---|---|
| Situação da frota | Quantas aeronaves em cada situação e quais são |
| Aeronave | Situação, panes abertas, inspeções e vencimentos de uma matrícula |
| Panes | Abertas ou resolvidas, por aeronave, sistema, período ou texto |
| Vencimentos | Vencidos e a vencer, por aeronave |
| Inspeções | Em andamento, com o progresso |
| Inventário | Itens instalados e busca por P/N ou S/N |
| Pedidos | Situação dos pedidos |
| Busca nos manuais | Documentos e páginas, com o trecho encontrado |
| Procedimento da pane | Procedimentos do FIM pela mensagem de falha ou pelo ATA |
| Página do manual | Texto da página, para o Claude responder citando a fonte |
| PDF do manual | O arquivo, ou o link para abri-lo |

A aeronave é informada pela **matrícula**, não pelo código interno. Toda resposta tirada de manual cita manual, revisão e página.

## 6. Entrega do PDF

| Onde se pede | O que chega |
|---|---|
| Linha de comando no computador | O arquivo, baixado pela API com a chave |
| iPhone, conversa comum | Um link que abre o PDF com um toque |
| iPhone, aba Code (sessão na nuvem) | O arquivo, **a confirmar em teste** |

**Por que um link na conversa comum:** o app só recebe arquivos de conectores aprovados no catálogo público da Anthropic. Um conector próprio não entra nessa regra.

**Por que ele expira:** quem abre o link é o navegador do celular, que não conhece a chave. Um link permanente, ou com a chave dentro, daria acesso a qualquer pessoa que o recebesse. O link temporário vale para um único documento, e o PDF já baixado continua com o militar.

> **Exceção à regra atual:** hoje todas as rotas de manuais exigem login. O link temporário abre sem login enquanto vale. Registrar em ADR ao implementar.

**Tamanho:** dos 6.192 PDFs do acervo, metade tem até 53 KB e 99% têm até 2 MB. O maior tem 37 MB.

## 7. Por que não um banco vetorial (RAG) agora

O acervo já tem 58.798 páginas de texto indexadas, com busca em milésimos de segundo. A busca atual falha com perguntas escritas por extenso: "gerador de partida remoção" acha 9 páginas, e "como faço para remover o gerador de partida" não acha nenhuma. O Claude contorna isso, porque transforma a pergunta em termos de busca e tenta variações.

O banco vetorial só entra se os testes com perguntas reais mostrarem falhas. Desenhos e esquemas elétricos não são interpretados: o índice só tem texto.

## 8. Etapas

Uma branch por etapa, a partir da `development`, com merge só depois da validação.

| Etapa | Conteúdo | Como validar |
|:-:|---|---|
| 1 | Chave de acesso, API e conector com frota, aeronave, panes, vencimentos, inspeções, inventário e pedidos | Em `localhost`, perguntar pela linha de comando e comparar com as telas. Cancelar a chave e confirmar a recusa |
| 2 | Manuais: busca, procedimento da pane, página, arquivo e link temporário | Em `localhost`, fazer cerca de 20 perguntas reais e conferir cada resposta no PDF. Confirmar que o link expira |
| 3 | Na VPS: HTTPS, cadastro no Claude e uso no celular | No iPhone, repetir os dois exemplos da seção 1. Testar a aba Code e o Claude Duet |

## 9. Cuidados

- **Os dados passam pela Anthropic:** respostas do SAA29, trechos de manuais e a conversa.
- **A IA pode errar.** Vale o que está no manual, por isso a resposta traz sempre a fonte.
- **A resposta reflete o que foi lançado.** Sistema desatualizado gera informação desatualizada.
- **Textos digitados no sistema são dados, não ordens.** Como a API só lê, uma instrução escrita dentro de uma pane não consegue alterar nada.
- **CSRF:** o conector recebe `POST` por exigência do protocolo. Ele fica fora da verificação de CSRF e, por isso, só pode aceitar a chave, nunca o cookie de sessão.
- **IP real atrás do proxy:** corrigir antes o LC-18, da etapa 12.
- **Outros militares:** cada um usa a própria conta do Claude e a própria chave. A Anthropic não permite que um sistema atenda vários usuários com a assinatura de uma pessoa.

## 10. Informações técnicas verificadas em 24/12/2026

- O conector próprio funciona nos planos individuais, aceita chave fixa e exige HTTPS na porta 443. É cadastrado pelo site do Claude e fica disponível no iPhone.
- O Claude Duet aceita conectores, mas a documentação não garante os próprios. Só o teste confirma.
- A biblioteca `mcp` 2.x é incompatível com as versões atuais de FastAPI e Pydantic. A 1.12.4 é aceita pelo `pip` com elas, em simulação de instalação.
- Limites do Claude por consulta: cerca de 150 mil caracteres e 240 segundos.

Conferir de novo antes de implementar, porque esses serviços mudam com frequência.

**Fontes:** [conectores próprios](https://support.claude.com/en/articles/11175166-get-started-with-custom-connectors-using-remote-mcp) · [conectores no celular](https://support.claude.com/en/articles/11176164-use-connectors-to-extend-claude-s-capabilities) · [envio de arquivos](https://support.claude.com/en/articles/18534325-send-files-to-connected-apps-and-save-files-from-them) · [ferramentas do Claude Code](https://code.claude.com/docs/en/tools-reference) · [uso da assinatura](https://code.claude.com/docs/en/legal-and-compliance)

## 11. Relação com o estudo "Hermes"

Esta proposta aproveita e substitui, no que divergir, o estudo de agosto de 2026 em [`feature_api_hermes/`](feature_api_hermes/feature_hermes_api_plan.md). Continuam valendo a API só de leitura e a chave guardada como hash. Mudam:

- a chave passa a ser do militar, e não de um serviço;
- o conector MCP substitui o `function calling` próprio;
- o banco vetorial deixa de ser previsto de início;
- avisos automáticos por Telegram ou WhatsApp ficam fora deste escopo.
