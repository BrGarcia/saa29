/* Painel de referências do visualizador.
 *
 * O botão "Referências" abre um painel com:
 *   - Citado por: os documentos que apontam para este, por manual, com as páginas em que o
 *     link está — clicar numa página abre o documento de origem ali;
 *   - Este documento cita: os documentos para os quais este aponta, com a página de destino
 *     do link; as páginas "aqui" levam o leitor ao ponto deste documento em que a citação
 *     está;
 *   - Citados, mas fora do acervo: links para arquivo ausente.
 *
 * Cada título tem ao lado o ⧉, que abre o documento ao lado deste (lado.js).
 * Os dados vêm de /manuais/api/links (um item por documento). O painel aberto fica lembrado neste
 * navegador: ao seguir uma referência, o próximo documento já abre com ele.
 */
(() => {
  "use strict";

  const caminho = document.body.dataset.caminho;
  const botao = document.getElementById("abrir-referencias");
  const painel = document.getElementById("referencias");
  const quadro = document.getElementById("quadro");
  if (!botao || !painel) return;
  const estado = painel.querySelector("[data-estado]");
  const filtro = document.getElementById("filtro-referencias");
  const CHAVE = "manuais.referencias";
  const MAX_PAGINAS = 12;
  let carregado = false;

  const url = (c) => "/manuais/doc/" + c.split("/").map(encodeURIComponent).join("/");

  function lembrar(aberto) {
    try {
      localStorage.setItem(CHAVE, aberto ? "1" : "0");
    } catch {
      /* sem armazenamento: só não lembra */
    }
  }

  function lembrado() {
    try {
      return localStorage.getItem(CHAVE) === "1";
    } catch {
      return false;
    }
  }

  function elemento(tag, propriedades = {}, filhos = []) {
    const el = document.createElement(tag);
    Object.assign(el, propriedades);
    for (const f of filhos) el.append(f);
    return el;
  }

  function irParaPagina(n) {
    const app = quadro.contentWindow && quadro.contentWindow.PDFViewerApplication;
    if (app && app.pdfViewer) app.pdfViewer.currentPageNumber = n;
  }

  /* Título que abre o documento, com o ⧉ que o abre ao lado. */
  function titulo(href, texto) {
    const ao = elemento("button", { type: "button", className: "ao-lado", textContent: "⧉" });
    ao.title = "Abrir ao lado";
    ao.setAttribute("aria-label", `Abrir ao lado: ${texto}`);
    ao.addEventListener("click", () => window.ManuaisLado?.abrirAoLado(href));
    return elemento("div", { className: "titulo" }, [elemento("a", { href, textContent: texto }), ao]);
  }

  /* Linha de páginas: links para outro documento (entrada) ou botões que rolam este (saída). */
  function paginas(rotulo, lista, fazer) {
    const linha = elemento("div", { className: "paginas" }, [rotulo]);
    for (const p of lista.slice(0, MAX_PAGINAS)) linha.append(fazer(p));
    if (lista.length > MAX_PAGINAS) linha.append(` +${lista.length - MAX_PAGINAS}`);
    return linha;
  }

  /* Agrupa por manual, na ordem que veio do servidor. */
  function porManual(itens) {
    const grupos = new Map();
    for (const it of itens) {
      const chave = it.sigla || it.manual || "";
      if (!grupos.has(chave)) grupos.set(chave, []);
      grupos.get(chave).push(it);
    }
    return grupos;
  }

  function preencher(bloco, itens, montarItem) {
    const secao = painel.querySelector(`[data-bloco="${bloco}"]`);
    const lista = secao.querySelector("[data-lista]");
    secao.querySelector("[data-n]").textContent = String(itens.length);
    lista.replaceChildren();
    const grupos = porManual(itens);
    for (const [manual, doManual] of grupos) {
      const grupo = elemento("div", { className: "grupo" });
      if (grupos.size > 1 || manual) grupo.append(elemento("h3", { textContent: manual || "—" }));
      const ul = elemento("ul");
      for (const it of doManual) {
        const li = montarItem(it);
        li.dataset.busca = `${it.origem_titulo || it.alvo_titulo || ""} ${manual}`.toLowerCase();
        ul.append(li);
      }
      grupo.append(ul);
      lista.append(grupo);
    }
    secao.hidden = itens.length === 0;
  }

  function itemEntrada(it) {
    return elemento("li", {}, [
      titulo(url(it.origem) + `#page=${it.paginas[0] || 1}`, it.origem_titulo),
      paginas(it.paginas.length > 1 ? "link nas páginas" : "link na página", it.paginas, (p) =>
        elemento("a", { href: url(it.origem) + `#page=${p}`, textContent: String(p) }),
      ),
    ]);
  }

  function itemSaida(it) {
    return elemento("li", {}, [
      titulo(url(it.alvo) + `#page=${it.alvo_pagina || 1}`, it.alvo_titulo),
      paginas("citado aqui, na página", it.paginas, (p) => {
        const b = elemento("button", { type: "button", textContent: String(p) });
        b.title = `Ir para a página ${p} deste documento`;
        b.addEventListener("click", () => irParaPagina(p));
        return b;
      }),
    ]);
  }

  function itemAusente(it) {
    return elemento("li", {}, [
      elemento("span", { className: "fora", textContent: it.alvo || "link sem arquivo válido" }),
      paginas("citado aqui, na página", it.paginas, (p) => {
        const b = elemento("button", { type: "button", textContent: String(p) });
        b.addEventListener("click", () => irParaPagina(p));
        return b;
      }),
    ]);
  }

  async function carregar() {
    carregado = true;
    let j;
    try {
      j = await apiFetch("/manuais/api/links?" + new URLSearchParams({ doc: caminho }));
    } catch {
      estado.textContent = "Não foi possível carregar as referências.";
      carregado = false;
      return;
    }
    preencher("entrada", j.entrada, itemEntrada);
    preencher("saida", j.saida.filter((s) => s.existe), itemSaida);
    preencher("ausente", j.saida.filter((s) => !s.existe), itemAusente);
    const avisos = [];
    if (!j.entrada.length && !j.saida.length) avisos.push("Nenhuma referência de ou para outros documentos.");
    if (!j.completo) avisos.push('A indexação ainda não terminou: "Citado por" pode estar incompleto.');
    estado.textContent = avisos.join(" ");
    estado.hidden = avisos.length === 0;
    painel.dataset.carregado = "1";
  }

  function abrir(aberto) {
    painel.hidden = !aberto;
    botao.setAttribute("aria-expanded", String(aberto));
    lembrar(aberto);
    if (aberto && !carregado) carregar();
  }

  botao.addEventListener("click", () => abrir(painel.hidden));
  painel.querySelector("[data-fechar]").addEventListener("click", () => {
    abrir(false);
    botao.focus();
  });
  painel.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      abrir(false);
      botao.focus();
    }
  });

  filtro.addEventListener("input", () => {
    const termo = filtro.value.trim().toLowerCase();
    for (const li of painel.querySelectorAll("li[data-busca]")) {
      li.hidden = termo !== "" && !li.dataset.busca.includes(termo);
    }
    for (const grupo of painel.querySelectorAll(".grupo")) {
      grupo.hidden = !grupo.querySelector("li:not([hidden])");
    }
  });

  // No celular o painel cobre o documento: lá ele só abre quando pedido.
  if (lembrado() && !matchMedia("(max-width: 600px)").matches) abrir(true);
})();
