# Guia Definitivo: Content Security Policy (CSP) no Projeto SAA29

## 1. O Que Está Acontecendo?
A Política de Segurança de Conteúdo (CSP) é uma camada de segurança implementada no backend (via cabeçalhos HTTP no FastAPI) que diz ao navegador do usuário **exatamente o que ele tem permissão para executar ou carregar**.

Recentemente, removemos a permissão `'unsafe-inline'` da diretiva `script-src` para proteger o SAA29 contra **Cross-Site Scripting (XSS)**. O XSS ocorre quando um atacante consegue injetar um código malicioso no sistema (por exemplo, no campo de "Descrição de uma Pane") e esse código é executado no navegador dos outros usuários. 

Ao proibir o `'unsafe-inline'`, o navegador **bloqueia sumariamente qualquer script que esteja escrito diretamente dentro do HTML**, aceitando apenas scripts que vêm de arquivos `.js` externos e confiáveis.

### ❌ O que a CSP passou a bloquear:
1. Tags `<script>` com código dentro (ex: `<script> const ID = 123; </script>`).
2. Atributos de evento inline no HTML (ex: `<button onclick="fazerAlgo()">`).
3. Estilos inline abusivos (dependendo da configuração de `style-src`).

---

## 2. Como Evoluir de Forma Segura (O Padrão SAA29)

Como usamos o Jinja2 (Backend HTML) em conjunto com JavaScript Vanilla (Frontend), é muito comum querermos passar variáveis do Python/Jinja para o Javascript.

Para que o projeto evolua sem gerar novos bloqueios de CSP, **toda nova página ou funcionalidade deve seguir estritamente as regras abaixo**:

### Regra 1: Jamais use Eventos Inline
Nunca coloque `onclick`, `onsubmit`, `onchange` diretamente no HTML.

**❌ Errado (Bloqueado pela CSP):**
```html
<!-- no template html -->
<button id="btn-salvar" onclick="salvarDados()">Salvar</button>
```

**✅ Correto (Padrão Seguro):**
```html
<!-- no template html -->
<button id="btn-salvar">Salvar</button>
```
```javascript
// no arquivo .js externo
document.getElementById('btn-salvar').addEventListener('click', salvarDados);
```

### Regra 2: Passagem de Variáveis via Atributos `data-*` (Recomendado)
Quando você precisar passar um ID ou uma variável do Jinja para o Javascript, não crie uma variável global em uma tag `<script>`. Use atributos HTML nativos, geralmente em elementos ocultos ou no próprio contêiner da página.

**❌ Errado (Bloqueado pela CSP):**
```html
<script>
    const PANE_ID = "{{ pane.id }}";
    const USUARIO_ATUAL = "{{ current_user.nome }}";
</script>
```

**✅ Correto (Padrão Seguro):**
```html
<!-- no template html -->
<div id="page-context" 
     data-pane-id="{{ pane.id }}" 
     data-usuario="{{ current_user.nome }}" 
     style="display: none;">
</div>
```
```javascript
// no arquivo .js externo
document.addEventListener("DOMContentLoaded", () => {
    const contextEl = document.getElementById("page-context");
    const paneId = contextEl.getAttribute("data-pane-id");
    const usuarioAtual = contextEl.getAttribute("data-usuario");
});
```

### Regra 3: Passagem de Dados Complexos (Listas/Objetos) via JSON Escapado
Se você precisa passar uma lista ou um objeto inteiro para o frontend, insira como texto (string JSON) no atributo `data-*` ou utilize uma tag `<script type="application/json">` (pois o navegador não tenta *executar* json, logo a CSP não bloqueia).

**✅ Padrão Seguro para Dados Complexos:**
```html
<script type="application/json" id="dados-iniciais">
    {{ meus_dados_em_json | safe }}
</script>
```
```javascript
// no arquivo .js externo
const dados = JSON.parse(document.getElementById('dados-iniciais').textContent);
```

---

## 3. Alternativa Avançada: O Uso de Nonces (Criptografia)
Se houver uma situação incontornável onde um script inline **precisa** ser utilizado (por exemplo, a inicialização de um widget de terceiros que não suporta arquivos externos), a solução é usar um **Nonce**.

Um Nonce é um token aleatório gerado pelo servidor a cada requisição.
1. O backend gera: `nonce="a1b2c3d4"`
2. O backend envia no header CSP: `script-src 'self' 'nonce-a1b2c3d4'`
3. O backend injeta no HTML: `<script nonce="a1b2c3d4"> console.log("Permitido!") </script>`

Como o atacante não tem como prever o nonce aleatório, se ele injetar um script no banco de dados, o script dele não terá o nonce correto e será bloqueado. 
*(Nota: Atualmente o SAA29 não utiliza nonces, pois a Regra 2 resolve 99% dos casos de forma muito mais simples).*

## Conclusão
A adoção estrita das **Regras 1 e 2** acima resolve definitivamente os atritos com a CSP. Toda vez que um novo desenvolvedor (ou uma IA) for criar uma página, ele deve ser lembrado que **"Scripts inline são estritamente proibidos na arquitetura do SAA29"**.

---

## 4. Auditoria por página

> **Última revisão:** 22/12/2026, por varredura de todos os templates e scripts de `app/web`.

**Resultado:** nenhum script inline, nenhum atributo de evento (`onclick` e similares), nenhum `javascript:` e nenhum `eval` em código próprio. A regra "Zero Inline Scripts" está cumprida em todas as páginas.

| Página / Template | Status | Como recebe os dados |
| :--- | :---: | :--- |
| `base.html` | ✅ | Token CSRF em `<meta name="csrf-token">` |
| `login.html` | ✅ | Formulário puro |
| `dashboard.html` | ✅ | API |
| `panes/lista.html` | ✅ | API |
| `panes/detalhe.html` | ✅ | `data-pane-id`. Anexo em PDF em `<canvas>` |
| `aeronaves.html` | ✅ | API |
| `efetivo.html` | ✅ | API |
| `inventario.html` | ✅ | API. Script separado para a conferência com o SILOMS |
| `vencimentos.html` | ✅ | API |
| `inspecoes/lista.html`, `inspecoes/detalhe.html` | ✅ | API e `data-*` |
| `calendario.html` | ✅ | API |
| `pedidos.html` | ✅ | API |
| `encarregado.html` | ✅ | API |
| `configuracoes.html` | ✅ | API. Scripts separados para inventário e publicações |
| `publicacoes/*.html` | ✅ | API, `data-*` e parte renderizada no servidor. PDF em `<canvas>` |
| `manuais/*.html` | ✅ | `data-*` e parte renderizada no servidor. PDF no visualizador do PDF.js, em moldura (ver §6) |
| `mobile/*.html` (`/m/`) | ✅ com pendência | API e `data-*`. Prévia de foto usa `blob:` (ver §4.1) |

### 4.1 Pendências conhecidas

Nenhuma delas permite executar script. O detalhe está em [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md).

| Achado | Problema | Correção que respeita a política |
| :--- | :--- | :--- |
| LC-09 | A prévia da foto no mobile usa `blob:`, que `img-src` não autoriza | Ler o arquivo como `data:`, já permitido |

> **Regra:** nenhuma pendência deve ser resolvida afrouxando a política. Em especial, `'unsafe-inline'`, `'unsafe-eval'` e `blob:` não entram em `script-src`.

### 4.2 Política em vigor

Definida em `app/shared/middleware/security.py`, junto com `X-Frame-Options: DENY` (exceção na §6):

```text
default-src 'self';
script-src 'self';
style-src 'self' 'unsafe-inline' https://fonts.googleapis.com;
font-src 'self' https://fonts.gstatic.com;
img-src 'self' data: https://*.r2.cloudflarestorage.com;
connect-src 'self' https://*.r2.cloudflarestorage.com;
frame-src 'self' https://*.r2.cloudflarestorage.com;
worker-src 'self'
```

`'unsafe-inline'` vale **apenas para estilos**. Os endereços do Cloudflare R2 existem para anexos e para o envio de edições direto do navegador.

### 4.3 Como conferir uma página nova

1. Procurar `<script>` com código e atributos `on...=` no template.
2. Abrir a página no navegador e checar o console por `Refused to ... Content Security Policy`.
3. Incluir a página na tabela acima.

---

## 5. Delta do viewer de PDF (módulo `publicacoes`, M1)

O viewer de manuais (`app/web/templates/publicacoes/viewer.html`,
`app/web/static/js/publicacoes_viewer.js`) usa PDF.js vendorizado
(`app/web/static/js/pdfjs/`, ver `README.md` daquela pasta) para renderizar o
PDF em `<canvas>` — nunca `<iframe>`/`<embed>`/`<object>` (decisão **D-F**,
`docs/backlog/modulo_publicacoes/03_especificacao_tecnica.md` §4.4): o
`X-Frame-Options: DENY` global bloqueia qualquer elemento que crie um
*browsing context*, mesmo same-origin — confirmado como bug real no
anexo em PDF das panes, que hoje usa o mesmo PDF.js (`pdf_anexo.js`, LC-10).

**Delta aplicado:** `worker-src 'self'` em `app/shared/middleware/security.py`.

**Por que só isso.** O PDF.js instancia o worker com
`new Worker(GlobalWorkerOptions.workerSrc, {type: "module"})`, apontando para
um arquivo same-origin (`/static/js/pdfjs/pdf.worker.min.mjs`) — não para uma
Blob URL. Isso significa que **nem seria estritamente necessário** declarar
`worker-src`, porque `default-src 'self'` já cobre o caso por fallback; a
diretiva foi tornada explícita mesmo assim, para o comportamento não depender
desse fallback se `default-src` for restringido no futuro. **Não foi preciso
`blob:`** — esse componente só entraria se o carregamento do worker caísse no
modo de compatibilidade do PDF.js (worker via Blob), o que não acontece aqui
porque o arquivo é servido pela mesma origem.

**Como isto foi verificado:** primeiro por leitura do PDF.js vendorizado
(`pdf.min.mjs`, versão `6.2.108`) e, depois, em Chrome real, com um documento do
acervo e nos dois temas: **nenhuma violação de CSP no console**. O registro está em
[`08_status_de_implementacao.md`](../backlog/modulo_publicacoes/08_status_de_implementacao.md).
Se uma atualização do PDF.js gerar violação, documente o ajuste nesta mesma seção.

**Outros dois pontos já cobertos sem mudança de CSP:**
- `connect-src 'self'` já existia e cobre o `fetch()` que o PDF.js faz para
  baixar o PDF (`/publicacoes/doc/{id}/pdf`) e o `fetch()` do próprio
  `apiFetch` para os metadados (`/publicacoes/api/documentos/{id}`) — ambos
  same-origin.
- `script-src 'self'` já cobre o `<script type="module">` que importa o
  build do PDF.js — módulos ES seguem a mesma diretiva de scripts clássicos,
  sem exceção própria de CSP.

---

## 6. Visualizador do módulo `manuais`

O módulo usa o visualizador oficial do PDF.js, sem alteração, em `app/web/static/vendor/pdfjs/`. Ele abre numa moldura (`<iframe>`) dentro da página do documento. **A CSP não mudou.**

**Moldura.** `X-Frame-Options` passa de `DENY` para `SAMEORIGIN` só nestes endereços:

- `/manuais` e o que vem abaixo dele;
- o `viewer.html` do PDF.js;
- `/login`, quando volta para `/manuais`. Sem isso, a sessão vencida não se renovaria dentro do lado a lado.

`SAMEORIGIN` aceita apenas páginas do próprio SAA29. O resto do sistema continua em `DENY`.

**Imagens.** O PDF.js usa `blob:` na impressão e nas miniaturas, que a política não aceita. `integracao.js` entrega essas imagens como `data:`, já permitido.

**WebAssembly.** A política impede a compilação, e o PDF.js segue sem ele. Nenhum dos 6.080 PDFs do acervo tem imagem JPEG 2000 ou JBIG2. Alguns usam perfil de cor, e nesses o console mostra um aviso, sem prejuízo da leitura.

**Verificação.** Os testes de `tests/manuais/navegador` abrem o Chrome e falham se a CSP barrar algo. `tests/manuais/test_seguranca.py` confere os cabeçalhos.
