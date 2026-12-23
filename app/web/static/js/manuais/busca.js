/* Busca: sugestões enquanto digita e filtros que se aplicam ao mudar.
 *
 * A cada tecla (com 150 ms de folga) pergunta a /manuais/api/sugestoes e mostra, abaixo do
 * campo, até 8 atalhos: mensagens de falha, manuais e documentos. É uma combobox: setas
 * percorrem, Enter abre o atalho escolhido — sem nenhum escolhido, Enter faz a busca normal —,
 * Esc fecha. Sem JavaScript, o campo é o de sempre.
 */
(() => {
  "use strict";

  const ESPERA_MS = 150;
  const ROTULO = { falha: "Código de falha", manual: "Manual", documento: "Documento" };
  let contador = 0;

  for (const campo of document.querySelectorAll("form.campo-busca input[name=q]")) {
    const form = campo.form;
    const lista = document.createElement("ul");
    lista.className = "sugestoes";
    lista.id = `sugestoes-${++contador}`;
    lista.setAttribute("role", "listbox");
    lista.setAttribute("aria-label", "Sugestões");
    lista.hidden = true;
    campo.insertAdjacentElement("afterend", lista);
    form.classList.add("com-sugestoes");
    campo.setAttribute("role", "combobox");
    campo.setAttribute("aria-autocomplete", "list");
    campo.setAttribute("aria-controls", lista.id);
    campo.setAttribute("aria-expanded", "false");

    let ativo = -1;
    let temporizador = 0;
    let pedido = 0; // só a resposta do último pedido conta
    const opcoes = () => [...lista.querySelectorAll("[role=option]")];

    function fechar() {
      lista.hidden = true;
      lista.replaceChildren();
      ativo = -1;
      campo.setAttribute("aria-expanded", "false");
      campo.removeAttribute("aria-activedescendant");
    }

    function marcar(i) {
      const todas = opcoes();
      ativo = todas.length ? (i + todas.length) % todas.length : -1;
      todas.forEach((o, k) => o.setAttribute("aria-selected", String(k === ativo)));
      if (ativo >= 0) {
        campo.setAttribute("aria-activedescendant", todas[ativo].id);
        todas[ativo].scrollIntoView({ block: "nearest" });
      } else {
        campo.removeAttribute("aria-activedescendant");
      }
    }

    function mostrar(itens) {
      lista.replaceChildren();
      ativo = -1;
      itens.forEach((it, i) => {
        const li = document.createElement("li");
        li.id = `${lista.id}-${i}`;
        li.setAttribute("role", "option");
        li.setAttribute("aria-selected", "false");
        li.dataset.url = it.url;
        li.dataset.tipo = it.tipo;
        const a = document.createElement("a");
        a.href = it.url;
        a.tabIndex = -1;
        const nome = document.createElement("span");
        nome.className = "nome";
        nome.textContent = it.rotulo; // sempre texto, nunca HTML
        const sub = document.createElement("span");
        sub.className = "sub";
        sub.textContent = [ROTULO[it.tipo], it.sub].filter(Boolean).join(" · ");
        a.append(nome, sub);
        li.append(a);
        lista.append(li);
      });
      lista.hidden = itens.length === 0;
      campo.setAttribute("aria-expanded", String(itens.length > 0));
    }

    async function consultar() {
      const q = campo.value.trim();
      const meu = ++pedido;
      if (q.length < 2) {
        fechar();
        return;
      }
      const params = new URLSearchParams({ q });
      for (const nome of ["colecao", "manual"]) {
        const el = form.elements[nome];
        if (el && el.value) params.set(nome, el.value);
      }
      try {
        const j = await apiFetch("/manuais/api/sugestoes?" + params);
        if (meu === pedido && document.activeElement === campo) mostrar(j.itens || []);
      } catch {
        if (meu === pedido) fechar(); // sem sugestão, a busca segue normal
      }
    }

    campo.addEventListener("input", () => {
      clearTimeout(temporizador);
      temporizador = setTimeout(consultar, ESPERA_MS);
    });
    campo.addEventListener("keydown", (e) => {
      if (lista.hidden) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        marcar(ativo + (e.key === "ArrowDown" ? 1 : -1));
      } else if (e.key === "Enter" && ativo >= 0) {
        e.preventDefault();
        location.assign(opcoes()[ativo].dataset.url);
      } else if (e.key === "Escape") {
        e.preventDefault();
        fechar();
      }
    });
    campo.addEventListener("blur", () => setTimeout(fechar, 150)); // deixa o clique chegar
    lista.addEventListener("mousedown", (e) => e.preventDefault()); // o campo não perde o foco
    form.addEventListener("submit", fechar);
  }

  // Cada filtro depende dos de cima: trocar um limpa os de baixo (a lista deles muda).
  const ABAIXO = {
    colecao: ["categoria", "manual", "capitulo"],
    categoria: ["manual", "capitulo"],
    manual: ["capitulo"],
  };
  for (const seletor of document.querySelectorAll("select[data-enviar]")) {
    seletor.addEventListener("change", () => {
      const form = seletor.form;
      for (const nome of ABAIXO[seletor.name] || []) {
        if (form.elements[nome]) form.elements[nome].value = "";
      }
      if (!form.elements.q.value.trim()) return; // sem consulta, só guarda a escolha
      form.requestSubmit();
    });
  }

  // A faixa "a busca ainda não lê todo o acervo" se atualiza sozinha durante uma leitura.
  const faixa = document.querySelector("[data-andamento]");
  async function atualizarFaixa() {
    try {
      const resposta = await fetch("/manuais/api/andamento");
      const andamento = resposta.ok ? await resposta.json() : undefined;
      if (andamento === null) return faixa.remove();
      if (andamento) {
        faixa.querySelector("[data-lidos]").textContent = andamento.indexados.toLocaleString("pt-BR");
        faixa.querySelector("[data-total]").textContent = andamento.total.toLocaleString("pt-BR");
      }
    } catch {
      /* sem rede: tenta de novo depois */
    }
    setTimeout(atualizarFaixa, 5000);
  }
  if (faixa) setTimeout(atualizarFaixa, 5000);
})();
