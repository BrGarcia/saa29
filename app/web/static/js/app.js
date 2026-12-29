// @ts-check

/**
 * static/js/app.js
 * Lógica Vanilla JS para MVP Tático SAA29.
 */

// ============================================================================
// DEFINIÇÕES DE TIPOS GLOBAIS (JSDoc Model Definitions)
// ============================================================================

/**
 * @typedef {Object} SAAUser
 * @property {number} id
 * @property {string} nome
 * @property {string} funcao
 * @property {string} [token]
 */

/**
 * @typedef {Object} Aeronave
 * @property {string} id
 * @property {string} matricula
 * @property {string} serial_number
 * @property {string} status
 * @property {boolean} [ativo]
 */

/**
 * @typedef {Object} TipoControle
 * @property {string} id
 * @property {string} nome
 * @property {string} [descricao]
 */

/**
 * @typedef {Object} Equipamento
 * @property {string} id
 * @property {string} part_number
 * @property {string} nome_generico
 * @property {string} [descricao]
 */

/**
 * @typedef {Object} RegraVencimento
 * @property {string} modelo_id
 * @property {string} tipo_controle_id
 * @property {number} periodicidade_meses
 * @property {string} [pn]
 * @property {string} [tipo_nome]
 */

/**
 * @typedef {Object} TipoInspecao
 * @property {string} id
 * @property {string} codigo
 * @property {string} nome
 * @property {string} [descricao]
 * @property {number} [duracao_dias]
 * @property {boolean} ativo
 */

// ============================================================================
// LOGICA DE TEMA E SESSÃO
// ============================================================================

const THEME_KEY = "saa29_theme";

/** @type {HTMLElement | null} */
const toggleThemeBtn = document.getElementById("theme-toggle");

/**
 * Inicializa o tema preferido do usuário ou carrega o padrão claro. A tela com
 * `data-tema-fixo` (as do celular) fica no tema dela, e a preferência não muda.
 * @returns {void}
 */
function initTheme() {
    if (document.documentElement.hasAttribute("data-tema-fixo")) return;
    let theme = localStorage.getItem(THEME_KEY);
    if (!theme) {
        // Default: Modo Claro (IGNORA preferência do SO se não houver escolha salva)
        theme = "light";
    }
    document.documentElement.setAttribute("data-theme", theme);
    updateThemeIcon(theme);
}

/**
 * Alterna entre tema claro e escuro.
 * @returns {void}
 */
function toggleTheme() {
    let currentTheme = document.documentElement.getAttribute("data-theme");
    let newTheme = currentTheme === "dark" ? "light" : "dark";
    
    document.documentElement.setAttribute("data-theme", newTheme);
    localStorage.setItem(THEME_KEY, newTheme);
    updateThemeIcon(newTheme);
}

/**
 * Atualiza o ícone do tema no botão correspondente.
 * @param {string} theme - "light" ou "dark"
 * @returns {void}
 */
function updateThemeIcon(theme) {
    if (!toggleThemeBtn) return;
    if (theme === "dark") {
        toggleThemeBtn.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.2 4.2l1.4 1.4M18.4 18.4l1.4 1.4M1 12h2M21 12h2M4.2 19.8l1.4-1.4M18.4 5.6l1.4-1.4"/></svg>`;
    } else {
        toggleThemeBtn.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`;
    }
}

// 2. JWT Cookies Interceptor logic

/** @type {Promise<boolean> | null} */
let refreshPromise = null;

/** @returns {string} Token CSRF desta página. */
function lerCsrf() {
    return document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
}

/**
 * Guarda na página o token CSRF que o servidor acabou de emitir.
 * @param {Response} response
 * @returns {void}
 */
function sincronizarCsrf(response) {
    const novo = response.headers.get("X-CSRF-Token");
    if (novo) document.querySelector('meta[name="csrf-token"]')?.setAttribute("content", novo);
}

/**
 * Pede um token CSRF novo. O cookie é comum a todas as abas, mas cada página
 * guarda o seu token: quando outra aba o troca, o daqui fica velho.
 * @returns {Promise<void>}
 */
async function renovarCsrf() {
    sincronizarCsrf(await fetch("/auth/me", {
        headers: { "X-CSRF-Token": lerCsrf() || "renovar" },
        credentials: "same-origin",
    }));
}

/**
 * POST das rotas de sessão (renovar e sair). Se o token CSRF estiver velho,
 * busca um novo e repete.
 * @param {string} url
 * @returns {Promise<Response>}
 */
async function postSessao(url) {
    const enviar = () => fetch(url, {
        method: "POST",
        headers: { "X-CSRF-Token": lerCsrf() },
        credentials: "same-origin",
        // Termina mesmo que a página mude: o cookie novo precisa chegar (LC-118).
        keepalive: true,
    });
    let res = await enviar();
    if (res.status === 403) {
        await renovarCsrf();
        res = await enviar();
    }
    sincronizarCsrf(res);
    return res;
}

/**
 * Tenta renovar a sessão via POST /auth/refresh (rotação de refresh token,
 * regrava os cookies HttpOnly `saa29_token`/`saa29_refresh_token`).
 * Compartilha uma única promise entre chamadas concorrentes — evita disparar
 * N refreshes em paralelo quando várias requisições recebem 401 ao mesmo
 * tempo (ex.: as abas do hub mobile buscando dados juntas).
 * @returns {Promise<boolean>} true se a renovação teve sucesso; false se o
 *   servidor a recusou, ou seja, a sessão acabou.
 * @throws {Error} se a conexão falhou ou foi interrompida pela troca de página.
 *   Não quer dizer que a sessão acabou.
 */
async function tentarRefresh() {
    if (!refreshPromise) {
        refreshPromise = (async () => {
            try {
                const res = await postSessao("/auth/refresh");
                if (res.status === 409) {
                    // Outra aba do navegador renovou agora há pouco. Os cookies
                    // são os mesmos: basta esperar a resposta dela chegar.
                    await new Promise((resolve) => setTimeout(resolve, 700));
                    return true;
                }
                return res.ok;
            } catch (e) {
                throw new Error("Falha de conexão ao renovar a sessão.");
            }
        })();
        refreshPromise.catch(() => {}).finally(() => { refreshPromise = null; });
    }
    return refreshPromise;
}

/**
 * Dados do usuário da sessão, renovando-a se o acesso tiver vencido.
 * @returns {Promise<any | null>} null se não houver sessão.
 */
async function obterSessao() {
    const consultar = () => fetch("/auth/me", { credentials: "same-origin" });
    let res = await consultar();
    if (res.status === 401 && await tentarRefresh()) res = await consultar();
    return res.ok ? res.json() : null;
}

/**
 * Guarda o mínimo que as telas usam para decidir o que mostrar. Não guarda token.
 * @param {any} dados Resposta de `/auth/me` ou do login.
 * @returns {void}
 */
function guardarSessao(dados) {
    const { id, nome, funcao, username, posto, oficinas, consultas, oficinas_ativas } = dados;
    localStorage.setItem("saa29_user", JSON.stringify({
        id, nome, funcao, username, posto, oficinas, consultas, oficinas_ativas,
    }));
}

/**
 * Troca o conteúdo da página por um aviso, quando o registro do endereço não existe
 * ou é de outra oficina. As duas situações dão a mesma mensagem, a do servidor.
 *
 * @param {string} mensagem
 * @param {string} endereco - Para onde o botão leva.
 * @param {string} rotulo
 * @returns {void}
 */
function mostrarRegistroNaoEncontrado(mensagem, endereco, rotulo) {
    const area = document.querySelector("main .registro-area") || document.querySelector("main.mobile-content");
    if (!area) return;
    const aviso = document.createElement("div");
    aviso.className = "card glass-panel registro-nao-encontrado";
    const texto = document.createElement("h2");
    texto.textContent = mensagem;
    const link = document.createElement("a");
    link.href = endereco;
    link.className = "btn btn-primary";
    link.textContent = rotulo;
    aviso.append(texto, link);
    area.replaceChildren(aviso);
}

/**
 * Limpa a sessão local do usuário e redireciona para a tela de login.
 * @returns {Promise<void>}
 */
async function clearAuth() {
    // 1. Limpeza Local imediata para garantir que a UI deslogue
    localStorage.removeItem("saa29_user");
    localStorage.removeItem("saa29_oficina");

    // 2. Tenta notificar o servidor (opcional para o cliente, mas bom para segurança)
    try {
        await postSessao("/auth/logout");
    } catch(e) {
        console.warn("Falha ao invalidar sessão no servidor:", e);
    }
    
    // 3. Redireciona sempre, independente do sucesso da chamada acima
    window.location.href = "/login";
}

/**
 * Converte para a data local (YYYY-MM-DD) do navegador. Diferente de
 * `d.toISOString().slice(0, 10)`, que usa o dia em UTC e por isso fica um
 * dia adiantado durante a noite em fusos negativos (ex: Brasil).
 *
 * @param {Date} d
 * @returns {string}
 */
function dataLocalIso(d) {
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    return `${yyyy}-${mm}-${dd}`;
}

/**
 * Data de hoje (YYYY-MM-DD) no fuso do navegador.
 *
 * @returns {string}
 */
function hojeLocalIso() {
    return dataLocalIso(new Date());
}

/**
 * Acrescenta as oficinas marcadas no seletor (oficinas.js) a uma leitura. O leitor de manuais não o tem.
 *
 * @param {string} endpoint
 * @param {string} metodo
 * @returns {string}
 */
function comOficinaDoSeletor(endpoint, metodo) {
    const oficinas = typeof Oficinas === "undefined" || metodo !== "GET" ? [] : Oficinas.selecionadas();
    if (!oficinas.length || /[?&]oficina=/.test(endpoint)) return endpoint;
    return `${endpoint}${endpoint.includes("?") ? "&" : "?"}${oficinas.map((o) => `oficina=${encodeURIComponent(o)}`).join("&")}`;
}

/**
 * Função utilitária para chamadas à API com suporte a CSRF e tratamento de erros automático.
 *
 * @param {string} endpoint - O endpoint da API (ex: "/aeronaves/")
 * @param {Omit<RequestInit, "body"> & { body?: any }} [options] - Opções extras da requisição HTTP
 * @returns {Promise<any>} O payload retornado em formato JSON
 */
async function apiFetch(endpoint, options = {}) {
    endpoint = comOficinaDoSeletor(endpoint, (options.method || "GET").toUpperCase());

    // Para endpoints na mesma origem, envia os Cookies de sessão (HttpOnly)
    options.credentials = 'same-origin';
    
    /** @type {Record<string, string>} */
    const headers = {
        ...(options.headers ? Object.fromEntries(new Headers(options.headers).entries()) : {})
    };

    // Auto-inject CSRF Token
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    if (csrfMeta) {
        headers["X-CSRF-Token"] = csrfMeta.getAttribute("content") || "";
    }

    // Auto-inject JSON se aplicável
    if (options.body && !(options.body instanceof FormData)) {
        if (typeof options.body === 'object') {
            options.body = JSON.stringify(options.body);
        }
        if (!headers["Content-Type"]) headers["Content-Type"] = "application/json";
    }

    try {
        const response = await fetch(endpoint, { ...options, headers });
        
        // Sincroniza o Token CSRF se o servidor enviar um novo no header
        sincronizarCsrf(response);

        // Token CSRF velho, trocado por outra aba: o servidor recusou antes de
        // gravar qualquer coisa. Essa é a única recusa que vem sem token novo;
        // a de permissão traz um. Renova e repete uma única vez (LC-114).
        const gravacao = !["GET", "HEAD"].includes((options.method || "GET").toUpperCase());
        if (response.status === 403 && gravacao && !response.headers.get("X-CSRF-Token") && !options._csrfRenovado) {
            await renovarCsrf();
            return await apiFetch(endpoint, { ...options, _csrfRenovado: true });
        }

        if (response.status === 401) {
            // Antes de expulsar o usuário, tenta renovar a sessão silenciosamente
            // (access token de 15 min) e repetir a requisição original uma única
            // vez. `_retried` evita loop infinito se o refresh "funcionar" mas o
            // novo token ainda for rejeitado.
            if (!options._retried) {
                const renovou = await tentarRefresh();
                if (renovou) {
                    return apiFetch(endpoint, { ...options, _retried: true });
                }
            }
            clearAuth();
            throw new Error("Sessão expirada.");
        }

        let data;
        try {
            data = await response.json();
        } catch(e) {
            data = null;
        }

        if (response.status === 403) {
            // 403 (Forbidden) pode ser erro de permissão (RBAC) ou CSRF.
            let errMsg = data?.detail || "Falha na sincronia de segurança (CSRF). Por favor, recarregue a página (F5).";
            if (typeof errMsg !== 'string') errMsg = JSON.stringify(errMsg);
            throw new Error(errMsg);
        }
        
        if (!response.ok) {
            let errMsg = data?.detail || "Erro desconhecido na API";
            if (Array.isArray(errMsg)) {
                // 422 do FastAPI: uma entrada por campo recusado.
                errMsg = errMsg.map((e) => {
                    const motivo = e.type === "missing" ? "obrigatório" : String(e.msg).replace("Value error, ", "");
                    return `${e.loc?.at(-1)}: ${motivo}`;
                }).join("; ");
            }
            if (typeof errMsg !== 'string') errMsg = JSON.stringify(errMsg);
            throw Object.assign(new Error(errMsg), { status: response.status });
        }

        // Total de registros das listas paginadas, para quem pediu.
        const total = response.headers.get("X-Total-Count");
        if (options.aoReceberTotal && total !== null) options.aoReceberTotal(Number(total));

        return data;
    } catch (error) {
        // @ts-ignore
        showToast(error.message, "error");
        throw error;
    }
}

// 3. Utilitários Globais (SEC-04)
/**
 * Prepara um texto para entrar em HTML montado como string, tanto entre tags
 * quanto dentro de atributo (`title="${escapeHtml(x)}"`). Por isso troca também
 * as aspas, que o `innerHTML` do navegador deixa passar.
 *
 * Prefira `textContent` e `createElement`, que dispensam esta função.
 *
 * @param {string | null | undefined} text - O texto que necessita de sanitização
 * @returns {string} O texto sanitizado em formato seguro para inserção no HTML
 */
function escapeHtml(text) {
    if (text === null || text === undefined) return "";
    const div = document.createElement('div');
    div.textContent = String(text);
    return div.innerHTML.replaceAll('"', '&quot;').replaceAll("'", '&#39;');
}

// 4. Sistema de Toasts Visuais Premium
/**
 * Exibe um toast visual customizável no canto da tela.
 * 
 * @param {string} message - A mensagem a ser exibida no Toast
 * @param {"success" | "error" | "info" | "warning"} [type] - O tipo do Toast
 * @returns {void}
 */
function showToast(message, type = "info", duracao = 4000) {
    let container = document.getElementById("toast-container");
    if (!container) {
        container = document.createElement("div");
        container.id = "toast-container";
        document.body.appendChild(container);
    }

    const toast = document.createElement("div");
    toast.className = `toast toast-${type}`;
    
    let icon = "";
    if(type === 'success') icon = `<svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path></svg>`;
    else if(type === 'error') icon = `<svg width="20" height="20" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12"></path></svg>`;

    const span = document.createElement("span");
    span.textContent = message;
    toast.innerHTML = icon;
    toast.appendChild(span);

    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(10px)';
        setTimeout(() => toast.remove(), 300);
    }, duracao);
}

/**
 * Avisa na hora da escolha que o arquivo passa do limite, em vez de recusar só
 * depois do envio (LC-119). Vale para todo campo com `data-limite-mb`. Roda antes
 * dos ouvintes da tela (captura) e não deixa a escolha chegar a eles.
 */
document.addEventListener("change", (ev) => {
    const campo = ev.target;
    if (!(campo instanceof HTMLInputElement) || !campo.dataset.limiteMb || !campo.files?.[0]) return;
    const limite = Number(campo.dataset.limiteMb);
    const arquivo = campo.files[0];
    const tamanho = arquivo.size / 1024 / 1024;
    if (tamanho <= limite) return;

    ev.stopImmediatePropagation();
    campo.value = "";
    // Para cima: 5,02 MB não pode aparecer como "5 MB, e o limite é 5 MB".
    const emMb = (Math.ceil(tamanho * 10) / 10).toLocaleString("pt-BR");
    const foto = arquivo.type.startsWith("image/");
    showToast(
        `${foto ? "A foto" : "O arquivo"} tem ${emMb} MB e o limite é ${limite.toLocaleString("pt-BR")} MB. `
        + `Não foi ${foto ? "anexada. Escolha outra, ou diminua a resolução da câmera e tire de novo." : "anexado."}`,
        "error", 9000);
}, true);

// Inicializações Automáticas
document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    if (toggleThemeBtn) {
        toggleThemeBtn.addEventListener("click", toggleTheme);
    }
    const logoutBtn = document.getElementById("logout-btn");
    if (logoutBtn) {
        logoutBtn.addEventListener("click", clearAuth);
    }
});
