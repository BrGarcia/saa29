/* Lado a lado.
 *
 * A tela /manuais/lado?a=...&b=... tem duas molduras, cada uma com uma tela de manuais (um
 * documento, ou o início e a busca para escolher o segundo). Este arquivo roda em toda tela de manuais e tem dois papéis:
 *
 *   na tela /lado — mantém o endereço de cima igual ao que cada lado mostra (recarregar ou
 *   copiar o endereço devolve os dois documentos, cada um na sua página), ajusta a divisão
 *   (arrastar, setas, duplo clique) e atende os pedidos dos lados;
 *
 *   em qualquer página — "abrir ao lado": Shift+clique num link para documento, o botão
 *   "Lado a lado" do visualizador e o ⧉ das Referências. Fora da tela /lado, abre a tela
 *   com esta página de um lado e o destino do outro; dentro dela, troca o lado vizinho e
 *   deixa este como está. Cada lado ganha na barra "Só este" e × (fechar este lado).
 */
(() => {
  "use strict";

  const aqui = (w = window) => w.location.pathname + w.location.search + w.location.hash;

  function relativo(url) {
    const u = new URL(url, location.href);
    return u.origin === location.origin ? u.pathname + u.search + u.hash : null;
  }

  // ---------------------------------------------------------------- tela /lado

  if (document.body.classList.contains("lado")) {
    const raiz = document.querySelector(".lados");
    const molduras = [...raiz.querySelectorAll("iframe")];
    const divisor = raiz.querySelector(".divisor");
    const CHAVE = "manuais.divisao";
    const empilhado = matchMedia("(max-width: 600px)");

    function endereco(f) {
      try {
        const w = f.contentWindow;
        if (w && w.location.href !== "about:blank") return aqui(w);
      } catch {
        /* moldura fora do sistema: não acontece, /lado só aceita endereço interno */
      }
      return f.getAttribute("src") || "/manuais";
    }

    function tituloDe(f) {
      try {
        return (f.contentDocument.title || "").replace(/\s+—\s+(Manuais|SAA29)$/, "");
      } catch {
        return "";
      }
    }

    function atualizar() {
      const [a, b] = molduras;
      const p = new URLSearchParams({ a: endereco(a), b: endereco(b) });
      history.replaceState(history.state, "", "/manuais/lado?" + p);
      document.title = `${tituloDe(a) || "…"} | ${tituloDe(b) || "…"} — Manuais`;
    }

    const daJanela = (w) => molduras.find((f) => f.contentWindow === w);
    const vizinha = (f) => molduras[f === molduras[0] ? 1 : 0];

    function acompanhar(f) {
      atualizar();
      try {
        // integracao.js avisa quando a posição de leitura muda (#page=N&zoom=...)
        f.contentWindow.addEventListener("manuais:posicao", atualizar);
        f.contentWindow.addEventListener("hashchange", atualizar);
      } catch {
        /* idem */
      }
    }
    for (const f of molduras) {
      f.addEventListener("load", () => acompanhar(f));
      // a moldura pode ter carregado antes deste script rodar
      try {
        const d = f.contentDocument;
        if (d && d.readyState === "complete" && d.location.href !== "about:blank") acompanhar(f);
      } catch {
        /* idem */
      }
    }

    window.ManuaisLado = {
      /* Abre `url` no lado vizinho ao de `origem` (a janela que pediu). */
      abrir(url, origem) {
        const de = daJanela(origem) || molduras[0];
        const alvo = vizinha(de);
        alvo.contentWindow.location.assign(url);
        alvo.focus();
      },
      /* Fecha o lado de `origem`: fica só o outro, em tela cheia. */
      fechar(origem) {
        location.assign(endereco(vizinha(daJanela(origem) || molduras[0])));
      },
      /* Fica só o lado de `origem`. */
      soEste(origem) {
        location.assign(endereco(daJanela(origem) || molduras[0]));
      },
    };

    // divisão entre os lados, em % do lado esquerdo (ou de cima, no celular)
    function dividir(p, guardar = false) {
      const v = Math.round(Math.min(80, Math.max(20, p)));
      raiz.style.setProperty("--divisao", v + "%");
      divisor.setAttribute("aria-valuenow", String(v));
      if (guardar) {
        try {
          localStorage.setItem(CHAVE, String(v));
        } catch {
          /* sem armazenamento: só não lembra */
        }
      }
      return v;
    }
    let atual = 50;
    try {
      atual = Number(localStorage.getItem(CHAVE)) || 50;
    } catch {
      /* idem */
    }
    atual = dividir(atual);

    const orientar = () =>
      divisor.setAttribute("aria-orientation", empilhado.matches ? "horizontal" : "vertical");
    orientar();
    empilhado.addEventListener("change", orientar);

    divisor.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      divisor.setPointerCapture(e.pointerId);
      raiz.classList.add("arrastando"); // as molduras não roubam o ponteiro no caminho
    });
    divisor.addEventListener("pointermove", (e) => {
      if (!divisor.hasPointerCapture(e.pointerId)) return;
      const r = raiz.getBoundingClientRect();
      atual = dividir(
        empilhado.matches ? ((e.clientY - r.top) / r.height) * 100 : ((e.clientX - r.left) / r.width) * 100,
      );
    });
    const soltar = (e) => {
      if (!divisor.hasPointerCapture(e.pointerId)) return;
      divisor.releasePointerCapture(e.pointerId);
      raiz.classList.remove("arrastando");
      dividir(atual, true);
    };
    divisor.addEventListener("pointerup", soltar);
    divisor.addEventListener("pointercancel", soltar);
    divisor.addEventListener("dblclick", () => (atual = dividir(50, true)));
    divisor.addEventListener("keydown", (e) => {
      const passo = { ArrowLeft: -5, ArrowUp: -5, ArrowRight: 5, ArrowDown: 5 }[e.key];
      if (passo) atual = dividir(atual + passo, true);
      else if (e.key === "Home") atual = dividir(20, true);
      else if (e.key === "End") atual = dividir(80, true);
      else if (e.key === "Enter") atual = dividir(50, true);
      else return;
      e.preventDefault();
    });
    return;
  }

  // ---------------------------------------------------------------- qualquer página

  let tela = null; // a tela /lado em volta desta página, se houver
  try {
    if (window.parent !== window && window.parent.document.body.classList.contains("lado")) {
      tela = window.parent;
    }
  } catch {
    /* moldura de outra origem: não é a tela /lado */
  }

  function abrirAoLado(url) {
    const destino = relativo(url);
    if (!destino) return;
    if (tela) tela.ManuaisLado.abrir(destino, window);
    else location.assign("/manuais/lado?" + new URLSearchParams({ a: aqui(), b: destino }));
  }
  window.ManuaisLado = { abrirAoLado };

  // Shift+clique num link para documento abre ao lado (Ctrl/Cmd+clique segue abrindo em
  // nova aba). Os links de dentro do PDF são tratados em integracao.js, que chama abrirAoLado.
  document.addEventListener("click", (e) => {
    if (!e.shiftKey || e.defaultPrevented || e.button !== 0) return;
    const a = e.target.closest && e.target.closest("a[href]");
    const destino = a && relativo(a.href);
    if (!destino || !destino.startsWith("/manuais/doc/")) return;
    e.preventDefault();
    abrirAoLado(destino);
  });

  const botaoLado = document.getElementById("abrir-lado");
  if (!tela) {
    botaoLado?.addEventListener("click", () =>
      location.assign("/manuais/lado?" + new URLSearchParams({ a: aqui(), b: "/manuais" })),
    );
    return;
  }

  // dentro da tela /lado: este lado ganha "Só este" e ×; o botão "Lado a lado" sai
  if (botaoLado) botaoLado.hidden = true;
  const barra = document.querySelector(".barra");
  if (!barra) return;
  const caixa = document.createElement("span");
  caixa.className = "acoes-lado";
  const so = document.createElement("button");
  so.type = "button";
  so.className = "botao-barra";
  so.dataset.lado = "so-este";
  const icone = document.createElement("span");
  icone.setAttribute("aria-hidden", "true");
  icone.textContent = "⤢";
  const rotulo = document.createElement("span");
  rotulo.className = "rotulo";
  rotulo.textContent = "Só este";
  so.append(icone, rotulo);
  so.title = "Fechar o outro lado e ficar só com este";
  so.setAttribute("aria-label", "Só este lado");
  so.addEventListener("click", () => tela.ManuaisLado.soEste(window));
  const fechar = document.createElement("button");
  fechar.type = "button";
  fechar.className = "botao-barra fechar-lado";
  fechar.dataset.lado = "fechar";
  fechar.textContent = "×";
  fechar.title = "Fechar este lado";
  fechar.setAttribute("aria-label", "Fechar este lado");
  fechar.addEventListener("click", () => tela.ManuaisLado.fechar(window));
  caixa.append(so, fechar);
  barra.append(caixa);
})();
