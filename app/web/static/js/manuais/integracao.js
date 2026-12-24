/* Ponte entre o PDF.js e as telas de manuais.
 *
 * A página /manuais/doc/<caminho> embute o visualizador oficial do PDF.js numa moldura. Este arquivo:
 *   1. diz ao PDF.js que o endereço-base do documento é a própria URL dela — com isso um
 *      link relativo para outro PDF vira, sem tabela nenhuma, outra URL /manuais/doc/...;
 *   2. ao chegar com um destino no fragmento (#NOME, #nameddest=NOME ou um destino explícito
 *      de GoToR), pergunta ao servidor a página e o ponto e posiciona;
 *   3. mantém no endereço de cima a posição de leitura (#page=N&zoom=...), para que o botão
 *      voltar devolva o leitor ao ponto em que estava e o endereço possa ser copiado;
 *   4. sem nada no fragmento, retoma o ponto em que o militar parou, guardado por pessoal.js;
 *   5. nos links para outro PDF, mostra ao passar o mouse o título do documento de destino, e
 *      marca os que apontam para arquivo ausente;
 *   6. Shift+clique num link para outro PDF abre o destino ao lado (lado.js);
 *   7. numa edição antiga (data-edicao), os links ficam dentro dela;
 *   8. adapta o visualizador ao SAA29: renova a sessão quando ela vence no meio da leitura e
 *      troca as imagens blob:, que a CSP proíbe, por data:.
 */
(() => {
  "use strict";

  const caminho = document.body.dataset.caminho;
  const quadro = document.getElementById("quadro");
  const aviso = document.getElementById("aviso");
  const urlDoc = location.href.split("#", 1)[0];
  const edicao = document.body.dataset.edicao || ""; // edição antiga, só para consulta
  const urlArquivo =
    "/manuais/arquivo/" +
    caminho.split("/").map(encodeURIComponent).join("/") +
    (edicao && `?edicao=${encodeURIComponent(edicao)}`);
  const VISUALIZADOR = "/static/vendor/pdfjs/web/viewer.html";

  let aplicativo = null; // PDFViewerApplication da moldura
  let rastreando = false; // só passa a gravar a posição depois de aplicar o destino de chegada
  let temporizador = 0;

  function decodificar(texto) {
    try {
      return decodeURIComponent(texto);
    } catch {
      return texto;
    }
  }

  /* O que o fragmento do endereço pede.
   *   #page=3&zoom=...    → repassado ao PDF.js como está
   *   #nameddest=NOME     → destino nomeado
   *   #NOME               → destino nomeado (é assim que o PDF.js monta o link de um GoToR)
   *   #[2,{"name":"Fit"}] → destino explícito de um GoToR: índice de página, a partir de 0
   */
  function lerFragmento(hash) {
    const bruto = hash.replace(/^#/, "");
    if (!bruto) return { tipo: "nada" };
    const texto = decodificar(bruto);
    if (texto.startsWith("[")) {
      try {
        const destino = JSON.parse(texto);
        if (Array.isArray(destino) && Number.isInteger(destino[0])) {
          return { tipo: "pagina", indice: destino[0] };
        }
      } catch {
        /* não era um destino explícito: segue como nome */
      }
    }
    if (bruto.includes("=")) {
      for (const par of bruto.split("&")) {
        const i = par.indexOf("=");
        if (i > 0 && par.slice(0, i).toLowerCase() === "nameddest") {
          return { tipo: "nome", nome: decodificar(par.slice(i + 1)) };
        }
      }
      return { tipo: "repassar", fragmento: bruto };
    }
    return { tipo: "nome", nome: texto };
  }

  function avisar(mensagem, tipo = "atencao") {
    aviso.textContent = mensagem;
    aviso.dataset.tipo = tipo;
    aviso.hidden = false;
    setTimeout(() => {
      aviso.hidden = true;
    }, 8000);
  }

  async function consultarDestino(pedido) {
    const parametros = new URLSearchParams({ doc: caminho });
    if (pedido.tipo === "nome") parametros.set("nome", pedido.nome);
    else parametros.set("pagina", String(pedido.indice));
    if (edicao) parametros.set("edicao", edicao);
    return apiFetch("/manuais/api/destino?" + parametros);
  }

  function visaoInicialPronta() {
    return new Promise((resolver) => {
      const conferir = () => {
        if (aplicativo.isInitialViewSet && aplicativo.pdfViewer.pagesCount > 0) resolver();
        else setTimeout(conferir, 30);
      };
      conferir();
    });
  }

  function posicionar(destino) {
    const visualizador = aplicativo.pdfViewer;
    if (destino.x !== null || destino.y !== null) {
      // XYZ com zoom nulo: vai ao ponto e mantém o zoom do leitor. Coordenada nula vale
      // "topo da página" (y) ou "encostado à esquerda" (x).
      visualizador.scrollPageIntoView({
        pageNumber: destino.pagina,
        destArray: [null, { name: "XYZ" }, destino.x, destino.y, null],
        ignoreDestinationZoom: true,
      });
    } else {
      visualizador.currentPageNumber = destino.pagina;
    }
    if (destino.resolucao === "primeira_pagina") {
      avisar("Ponto exato não localizado neste documento — aberto na primeira página.");
    } else if (destino.resolucao === "prefixo") {
      // O link aponta para uma seção; abre no primeiro ponto dela.
      avisar("Aberto no início da seção indicada pelo link.", "info");
    }
    document.documentElement.dataset.destino = destino.resolucao;
    document.documentElement.dataset.pagina = String(destino.pagina);
  }

  async function aplicarFragmento(hash, promessaDoDestino) {
    const pedido = lerFragmento(hash);
    await visaoInicialPronta();
    try {
      if (pedido.tipo === "repassar") {
        aplicativo.pdfLinkService.setHash(pedido.fragmento);
      } else if (pedido.tipo === "nome" || pedido.tipo === "pagina") {
        posicionar(await (promessaDoDestino || consultarDestino(pedido)));
      }
    } catch (erro) {
      console.error("integracao:", erro);
      avisar("Não foi possível localizar o ponto de destino.");
    }
    rastreando = true;
    document.documentElement.dataset.pronto = "1";
  }

  function registrarPosicao(evento) {
    if (!rastreando || !evento.location?.pdfOpenParams) return;
    clearTimeout(temporizador);
    const fragmento = evento.location.pdfOpenParams;
    temporizador = setTimeout(() => {
      // replaceState não cria entrada no histórico nem dispara "hashchange".
      history.replaceState(history.state, "", urlDoc + fragmento);
      window.dispatchEvent(new Event("manuais:posicao")); // a tela lado a lado acompanha
    }, 250);
  }

  /* Título do documento de destino ao passar o mouse num link para outro PDF.
   * Uma consulta por página de links (/manuais/api/itens), guardada aqui. */
  const titulos = new Map(); // caminho → {existe, titulo, manual} | Promise
  const prefixoDoc = location.origin + (edicao ? `/manuais/edicoes/${edicao}/doc/` : "/manuais/doc/");
  const DICA_LADO = "\nShift+clique: abrir ao lado";
  // Na tela lado a lado, o link troca só este lado (a moldura de cima); sozinho, a janela toda.
  const ALVO = window.parent === window ? "_top" : "_parent";

  function caminhoDoLink(href) {
    if (!href || !href.startsWith(prefixoDoc)) return null;
    const semFragmento = href.slice(prefixoDoc.length).split("#", 1)[0];
    try {
      return semFragmento.split("/").map(decodeURIComponent).join("/");
    } catch {
      return null;
    }
  }

  async function dicas(camada) {
    const ancoras = [...camada.querySelectorAll("a[href]")]
      .map((a) => ({ a, caminho: caminhoDoLink(a.href) }))
      .filter((x) => x.caminho && x.caminho !== caminho);
    const novos = [...new Set(ancoras.map((x) => x.caminho))].filter((c) => !titulos.has(c));
    if (novos.length) {
      const pedido = apiFetch("/manuais/api/itens", {
        method: "POST",
        body: { documentos: novos },
      }).catch(() => ({ documentos: {} }));
      for (const c of novos) titulos.set(c, pedido.then((r) => r.documentos[c] || null));
    }
    for (const { a, caminho: alvo } of ancoras) {
      const info = await titulos.get(alvo);
      if (!info) continue;
      if (info.existe) {
        a.title = (info.manual ? `${info.titulo} — ${info.manual}` : info.titulo) + DICA_LADO;
      } else {
        a.title = "Documento não encontrado no acervo";
        a.classList.add("link-ausente");
      }
    }
  }

  function adaptar(janela) {
    // O acesso vence a cada 15 minutos e o PDF.js pede o documento aos poucos: sem isto, uma
    // leitura longa pararia de carregar páginas.
    const buscar = janela.fetch.bind(janela);
    janela.fetch = async (...pedido) => {
      const resposta = await buscar(...pedido);
      return resposta.status === 401 && (await tentarRefresh()) ? buscar(...pedido) : resposta;
    };
    // Impressão e miniaturas mostram cada página como imagem blob:, que a CSP proíbe. A mesma
    // imagem vai como data:, já permitida.
    const comoData = new WeakMap();
    const prototipo = janela.HTMLCanvasElement.prototype;
    const toBlob = prototipo.toBlob;
    prototipo.toBlob = function (devolver, ...opcoes) {
      toBlob.call(
        this,
        (blob) => {
          if (!blob) return devolver(blob);
          const leitor = new janela.FileReader();
          leitor.onload = () => {
            comoData.set(blob, leitor.result);
            devolver(blob);
          };
          leitor.onerror = () => devolver(blob);
          leitor.readAsDataURL(blob);
        },
        ...opcoes,
      );
    };
    const createObjectURL = janela.URL.createObjectURL.bind(janela.URL);
    janela.URL.createObjectURL = (objeto) => comoData.get(objeto) ?? createObjectURL(objeto);
  }

  // O PDF.js avisa a página de cima, antes de iniciar, que o visualizador foi carregado.
  document.addEventListener("webviewerloaded", (evento) => {
    const janela = evento.detail?.source;
    if (!janela || janela !== quadro.contentWindow) return;
    const opcoes = janela.PDFViewerApplicationOptions;
    adaptar(janela);
    // Ferramentas escondidas e rodapé de impressão.
    const estilo = janela.document.createElement("link");
    estilo.rel = "stylesheet";
    estilo.href = "/static/css/manuais_visualizador.css";
    janela.document.head.append(estilo);
    // O endereço-base contra o qual os links para outro PDF são resolvidos.
    opcoes.set("docBaseUrl", urlDoc);
    // O PDF.js retomaria a última posição lida neste navegador, que pode ser a de outro militar.
    // Quem retoma é este arquivo, com a posição guardada para quem entrou.
    opcoes.set("viewOnLoad", 1);
    opcoes.set("disablePreferences", true);
    opcoes.set("localeProperties", { lang: "pt-BR" });
    // 1 = claro, 2 = escuro: o tema do SAA29, não o do sistema operacional.
    opcoes.set("viewerCssTheme", document.documentElement.dataset.theme === "dark" ? 2 : 1);
    aplicativo = janela.PDFViewerApplication;
    aplicativo.initializedPromise.then(() => {
      aplicativo.eventBus.on("updateviewarea", registrarPosicao);
      aplicativo.eventBus.on("annotationlayerrendered", (e) => {
        const camada = e.source?.div?.querySelector(".annotationLayer");
        if (!camada) return;
        // Link para outro PDF abre na mesma aba, mesmo quando o PDF pede janela nova
        // (/NewWindow true, que o PDF.js traduz em target="_blank"). Ctrl/Cmd+clique e o
        // botão do meio continuam abrindo em outra aba, pelo próprio navegador.
        // E, sendo endereço deste mesmo sistema, o link informa de onde veio: é o que a página
        // "documento não encontrado" mostra. O PDF.js marca todo link "noreferrer".
        for (const a of camada.querySelectorAll("a[href]")) {
          if (caminhoDoLink(a.href) === null) continue;
          a.target = ALVO;
          a.rel = "nofollow";
        }
        // Shift+clique abre ao lado (o navegador abriria uma janela nova).
        if (!camada.dataset.lado) {
          camada.dataset.lado = "1";
          camada.addEventListener("click", (ev) => {
            if (!ev.shiftKey) return;
            const a = ev.target.closest("a[href]");
            if (!a || caminhoDoLink(a.href) === null) return;
            ev.preventDefault();
            window.ManuaisLado?.abrirAoLado(a.href);
          });
        }
        if (!edicao) dicas(camada).catch(() => {}); // os títulos vêm do índice, que é do acervo em uso
      });
      aplicativo.eventBus.on("pagesinit", () => aplicarFragmento(inicial, destinoDeChegada), {
        once: true,
      });
    });
  });

  // Mesmo documento, outro ponto: link para o próprio arquivo ou endereço editado à mão.
  window.addEventListener("hashchange", () => {
    if (!aplicativo) return;
    rastreando = false;
    aplicarFragmento(location.hash, null);
  });

  // Chegada: a consulta ao servidor sai em paralelo com o carregamento do visualizador.
  const inicial = location.hash || document.body.dataset.posicao || "";
  const chegada = lerFragmento(inicial);
  const destinoDeChegada =
    chegada.tipo === "nome" || chegada.tipo === "pagina" ? consultarDestino(chegada) : null;
  destinoDeChegada?.catch(() => {}); // o erro é tratado em aplicarFragmento
  quadro.src =
    VISUALIZADOR +
    "?file=" +
    encodeURIComponent(urlArquivo) +
    (chegada.tipo === "repassar" ? "#" + chegada.fragmento : "");
})();
