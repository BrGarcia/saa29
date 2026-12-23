/**
 * Página que o usuário tentou abrir (`?voltar=`), ou o Dashboard. Só aceita
 * endereço deste mesmo site: o parâmetro pode vir de um link de terceiros.
 */
function destinoAposLogin() {
    const voltar = new URLSearchParams(window.location.search).get("voltar");
    if (voltar) {
        try {
            const url = new URL(voltar, window.location.origin);
            if (url.origin === window.location.origin && url.pathname !== "/login") {
                // O navegador mantém no endereço do login o ponto pedido (#página
                // de um manual), que não chega ao servidor.
                return url.pathname + url.search + window.location.hash;
            }
        } catch (e) { /* endereço inválido */ }
    }
    return "/dashboard";
}

// Se a sessão ainda vale, ou pode ser renovada, segue para a página pedida.
// Caso contrário, limpa dados locais stale e permanece no login.
document.addEventListener("DOMContentLoaded", async () => {
    const form = document.getElementById('loginForm');
    if (form) {
        form.addEventListener('submit', handleLogin);
    }

    if (localStorage.getItem("saa29_user")) {
        try {
            if (await obterSessao()) { // app.js
                window.location.replace(destinoAposLogin());
                return;
            }
        } catch (e) { /* rede falhou, fica no login */ }
        // Sessão inválida — limpa dados locais stale
        localStorage.removeItem("saa29_user");
    }
});

async function handleLogin(e) {
    e.preventDefault();

    const form = document.getElementById('loginForm');
    const loginBtn = document.getElementById('loginBtn');
    const formData = new FormData(form);

    loginBtn.disabled = true;
    loginBtn.innerHTML = 'Conectando...';

    try {
        // Busca o token CSRF da meta tag renderizada pelo backend.
        const csrfMeta = document.querySelector('meta[name="csrf-token"]');
        const csrfToken = csrfMeta ? (csrfMeta.getAttribute('content') || '') : '';
        if (!csrfToken) {
            const msg = "Erro de segurança (CSRF). Recarregue a página.";
            if (typeof showToast === "function") showToast(msg, "error");
            else alert(msg);
            throw new Error(msg);
        }

        // O endpoint do FastAPI com OAuth2PasswordRequestForm aceita FormData urlencoded
        const enviar = () => fetch('/auth/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                'X-CSRF-Token': lerCsrf()
            },
            credentials: 'same-origin',
            body: new URLSearchParams(formData)
        });
        let response = await enviar();
        if (response.status === 403 && !response.headers.get('X-CSRF-Token')) {
            // Outra aba trocou o token CSRF (LC-114).
            await renovarCsrf();
            response = await enviar();
        }

        // Sincroniza o token CSRF rotacionado pelo middleware nesta resposta
        // (200, 401 ou 429) — sem isso, a 2a tentativa reenvia o token velho
        // da meta tag contra o cookie ja rotacionado e leva 403 de CSRF.
        const novoCsrfToken = response.headers.get('X-CSRF-Token');
        if (novoCsrfToken && csrfMeta) {
            csrfMeta.setAttribute('content', novoCsrfToken);
        }

        if (!response.ok) {
            const data = await response.json().catch(() => ({}));
            let msg = 'Credenciais inválidas ou erro no servidor.';
            if (data.detail) {
                msg = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
            }
            if (response.status === 429) {
                msg = data.detail || "Muitas tentativas. Tente novamente mais tarde.";
            }
            if (typeof showToast === "function") showToast(msg, "error");
            else alert(msg);
            throw new Error(msg);
        }

        const data = await response.json();

        // Grava APENAS metadados mínimos necessários para renderização UI condicional
        if (data.usuario) {
            const minUser = {
                id: data.usuario.id,
                nome: data.usuario.nome,
                funcao: data.usuario.funcao,
                username: data.usuario.username,
                posto: data.usuario.posto
            };
            localStorage.setItem("saa29_user", JSON.stringify(minUser));
        }
        if (typeof showToast === "function") showToast("Acesso autorizado. Carregando Painel...", "success");
        else alert("Acesso autorizado");

        // Redireciona para a página pedida ou para o Dashboard
        setTimeout(() => {
            window.location.href = destinoAposLogin();
        }, 800);

    } catch (err) {
        console.error(err);
    } finally {
        loginBtn.disabled = false;
        loginBtn.innerHTML = 'Autenticar';
    }
}
