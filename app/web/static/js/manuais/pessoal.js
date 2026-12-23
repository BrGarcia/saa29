/* Favoritos, recentes e histórico do militar da sessão, guardados no servidor.
 *
 *   em qualquer tela    a estrela liga e desliga o favorito;
 *   no visualizador     registra o documento aberto e, enquanto se lê, o ponto da leitura;
 *   nas listas          o × tira uma linha, o filtro esconde o que não casa e "Importar"
 *                       envia o arquivo escolhido.
 *
 * Todo pedido leva o militar da página: se outro entrou no mesmo navegador, em outra aba, o
 * servidor recusa em vez de gravar no nome errado.
 */
(() => {
  "use strict";

  const usuario = document.querySelector("[data-usuario]")?.dataset.usuario;
  if (!usuario) return;

  function pedir(endereco, opcoes = {}) {
    return apiFetch("/manuais/api/" + endereco, {
      ...opcoes,
      headers: { "X-Manuais-Usuario": usuario },
    });
  }

  /* Anotações enviadas ao sair da página: ninguém fica para repetir o envio se o token CSRF foi
   * trocado por outra aba, se a sessão venceu ou se a rede caiu. A cópia fica no navegador, no
   * nome do militar, e a próxima tela de manuais que ele abrir a envia de novo. Repetir não
   * duplica: cada anotação tem o seu código. */
  const COPIAS = `manuais_anotacoes_saida:${usuario}:`;
  const RECEM_ANOTADO = "manuais_recem_anotado"; // o documento de onde se acabou de sair
  const MAX_TENTATIVAS = 5;

  function reservar(corpo) {
    sessionStorage.setItem(RECEM_ANOTADO, JSON.parse(corpo).doc);
    const chave = COPIAS + Date.now() + ":" + Math.random();
    try {
      localStorage.setItem(chave, JSON.stringify({ corpo, tentativas: 0 }));
      return chave;
    } catch {
      return null; // navegador sem espaço
    }
  }

  const liberar = (chave) => chave && localStorage.removeItem(chave);

  /* Devolve os documentos que receberam anotações agora. */
  async function reenviar() {
    const anotados = [];
    const chaves = Object.keys(localStorage).filter((chave) => chave.startsWith(COPIAS));
    for (const chave of chaves.sort()) {
      const copia = JSON.parse(localStorage.getItem(chave) || "null");
      if (!copia) continue;
      try {
        await pedir("anotacoes", { method: "PUT", body: copia.corpo });
        liberar(chave);
        anotados.push(JSON.parse(copia.corpo).doc);
      } catch {
        copia.tentativas += 1;
        if (copia.tentativas >= MAX_TENTATIVAS) liberar(chave);
        else localStorage.setItem(chave, JSON.stringify(copia));
      }
    }
    return anotados;
  }

  const reenviadas = reenviar();
  window.ManuaisPessoal = { pedir, reservar, liberar, reenviadas };

  // "Minhas anotações": o servidor pode ter montado a lista um instante antes de receber as
  // anotações do documento de onde se veio. Refaz a tela, uma vez.
  if (document.getElementById("anotacoes")) {
    const recem = sessionStorage.getItem(RECEM_ANOTADO);
    sessionStorage.removeItem(RECEM_ANOTADO);
    reenviadas.then((anotados) => {
      const lista = [...document.querySelectorAll("[data-remover='anotacoes']")];
      const falta = [recem, ...anotados].some(
        (x) => x && !lista.some((botao) => botao.dataset.caminho === x),
      );
      if (falta) setTimeout(() => location.reload(), 300);
    });
  }

  // ---------------------------------------------------------------- estrela

  function pintar(botao, ligado) {
    botao.setAttribute("aria-pressed", String(ligado));
    botao.querySelector("[aria-hidden]").textContent = ligado ? "★" : "☆";
    botao.querySelector(".rotulo").textContent = ligado ? "Favorito" : "Favoritar";
    botao.title = ligado ? "Tirar dos favoritos" : "Favoritar";
  }

  for (const botao of document.querySelectorAll("[data-fav-tipo]")) {
    botao.addEventListener("click", async () => {
      const item = { tipo: botao.dataset.favTipo, caminho: botao.dataset.favCaminho };
      const ligar = botao.getAttribute("aria-pressed") !== "true";
      botao.disabled = true;
      try {
        if (ligar) await pedir("favoritos", { method: "PUT", body: item });
        else await pedir("favoritos?" + new URLSearchParams(item), { method: "DELETE" });
        pintar(botao, ligar);
      } catch {
        /* apiFetch já avisou */
      } finally {
        botao.disabled = false;
      }
    });
  }

  // ---------------------------------------------------------------- leitura

  const doc = document.body.dataset.caminho;
  if (doc) {
    const ESPERA = 3000; // parado neste ponto por 3 s: é onde se está lendo
    let pendente = null;
    let temporizador = 0;

    const guardar = (saindo = false) => {
      clearTimeout(temporizador);
      if (pendente === null) return;
      const posicao = pendente;
      pendente = null;
      pedir("leituras", { method: "PUT", body: { doc, posicao }, keepalive: saindo }).catch(() => {});
    };

    pedir("leituras", { method: "PUT", body: { doc } }).catch(() => {});
    window.addEventListener("manuais:posicao", () => {
      pendente = location.hash;
      clearTimeout(temporizador);
      temporizador = setTimeout(guardar, ESPERA);
    });
    // antes de o navegador pedir a próxima página, enquanto o token desta ainda vale
    window.addEventListener("beforeunload", () => guardar(true));
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "hidden") guardar(true);
    });
  }

  // ---------------------------------------------------------------- listas

  /* true na primeira vez não apaga: o botão pede um segundo clique em 5 segundos. */
  function falta(botao) {
    const pergunta = botao.dataset.confirmar;
    if (!pergunta || botao.classList.contains("armado")) return false;
    const antes = botao.textContent;
    botao.textContent = pergunta;
    botao.classList.add("armado");
    setTimeout(() => {
      botao.textContent = antes;
      botao.classList.remove("armado");
    }, 5000);
    return true;
  }

  for (const botao of document.querySelectorAll("[data-remover]")) {
    botao.addEventListener("click", async () => {
      if (falta(botao)) return;
      const { remover, tipo, caminho } = botao.dataset;
      const qual = new URLSearchParams();
      if (caminho) qual.set(remover === "favoritos" ? "caminho" : "doc", caminho);
      if (remover === "favoritos") qual.set("tipo", tipo);
      botao.disabled = true;
      try {
        await pedir(`${remover}?${qual}`, { method: "DELETE" });
        location.reload(); // refaz as contagens e os grupos
      } catch {
        botao.disabled = false;
      }
    });
  }

  const filtro = document.querySelector("[data-filtro]");
  filtro?.addEventListener("input", () => {
    const termo = filtro.value.trim().toLowerCase();
    for (const li of document.querySelectorAll("li[data-busca]")) {
      li.hidden = !li.dataset.busca.includes(termo);
    }
    for (const grupo of document.querySelectorAll("[data-grupo]")) {
      grupo.hidden = !grupo.querySelector("li:not([hidden])");
    }
  });

  for (const campo of document.querySelectorAll("[data-importar]")) {
    campo.addEventListener("change", async () => {
      const arquivo = campo.files[0];
      if (!arquivo) return;
      const saida = document.querySelector("[data-resultado]");
      const corpo = new FormData();
      corpo.append("arquivo", arquivo);
      campo.disabled = true;
      saida.textContent = "Importando…";
      try {
        const r = await pedir(campo.dataset.importar + "/importar", { method: "POST", body: corpo });
        saida.replaceChildren(paragrafo(r.mensagem));
        if (r.importados) {
          const ver = document.createElement("button");
          ver.type = "button";
          ver.className = "botao-texto";
          ver.textContent = "Atualizar a lista";
          ver.addEventListener("click", () => location.reload());
          saida.append(ver);
        }
        if (r.fora.length) {
          const lista = document.createElement("ul");
          lista.className = "fora-do-acervo";
          for (const nome of r.fora.slice(0, 30)) {
            const li = document.createElement("li");
            li.textContent = nome;
            lista.append(li);
          }
          saida.append(paragrafo("Não estão no acervo:"), lista);
          if (r.fora.length > 30) saida.append(paragrafo(`… e mais ${r.fora.length - 30}.`));
        }
      } catch (erro) {
        saida.textContent = erro.message;
      } finally {
        campo.disabled = false;
        campo.value = "";
      }
    });
  }

  function paragrafo(texto) {
    const p = document.createElement("p");
    p.textContent = texto;
    return p;
  }
})();
