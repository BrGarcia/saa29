/* Anotações do militar — realce, nota e desenho — que voltam ao reabrir o documento.
 *
 * As ferramentas são as do próprio PDF.js. O que ele não faz é guardar: este arquivo leva cada
 * anotação ao servidor e a recria quando o documento abre. O PDF do acervo nunca é alterado.
 *
 *   salvar     a cada 1,5 s e ao sair da página, só o que mudou: anotações novas, mudadas e
 *              apagadas. Cada uma tem um código próprio (uid), e por isso o mesmo documento
 *              pode estar aberto em duas abas sem que uma apague o que a outra fez. Ao sair, uma
 *              cópia fica no navegador até a próxima tela confirmar que chegou (pessoal.js);
 *   restaurar  quando a camada de edição de uma página termina de desenhar
 *              ("annotationeditorlayerrendered"): `layer.deserialize` + `layer.add`;
 *   revisão    junto vai a identidade do PDF (fingerprint). Se o arquivo mudou, as anotações
 *              voltam assim mesmo, com um aviso para conferir as posições.
 *
 * Imagem, assinatura e comentário ficam escondidos (manuais_visualizador.css): o PDF.js não os
 * recria numa nova sessão.
 */
(() => {
  "use strict";

  const doc = document.body.dataset.caminho;
  const quadro = document.getElementById("quadro");
  if (!doc || !quadro || !window.ManuaisPessoal) return;
  const { pedir, reservar, liberar, reenviadas } = window.ManuaisPessoal;

  const TIPOS = new Set([3, 9, 15]); // nota, realce e desenho à mão
  const LIMITE_AO_SAIR = 60000; // o navegador só garante envios de até 64 KB ao fechar a página
  const TENTAR_DE_NOVO = 15000;
  const RENOVAR = 10 * 60000; // o acesso dura 15 minutos

  let app = null;
  const uids = new WeakMap(); // anotação na tela → uid
  const noServidor = new Map(); // uid → JSON como está guardado, das que estão na tela
  const recriadaEm = new Map(); // uid → quando voltou à tela, nos primeiros segundos
  const restauradas = new Set(); // páginas já recriadas
  const pendentes = new Map(); // índice da página → anotações guardadas, ainda não na tela
  const marcas = document.documentElement.dataset;

  function avisar(texto) {
    const aviso = document.getElementById("aviso");
    aviso.textContent = texto;
    aviso.dataset.tipo = "atencao";
    aviso.hidden = false;
    setTimeout(() => (aviso.hidden = true), 10000);
  }

  // Pedido junto com o carregamento do visualizador; as páginas esperam por ele.
  const buscar = () => pedir("anotacoes?" + new URLSearchParams({ doc }));
  const guardadas = reenviadas.then(buscar).then(
    (r) => {
      for (const a of r.anotacoes) {
        const p = a.dados.pageIndex;
        if (!pendentes.has(p)) pendentes.set(p, []);
        pendentes.get(p).push(a);
      }
      return r;
    },
    () => {
      avisar("Não foi possível carregar as suas anotações. Recarregue a página para vê-las.");
      return { fingerprints: [], anotacoes: [] };
    },
  );

  // crypto.randomUUID só existe em HTTPS ou localhost; este serve também na rede interna.
  function novoUid() {
    return Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) =>
      b.toString(16).padStart(2, "0"),
    ).join("");
  }

  // Float32Array vira lista comum, com três casas: basta para a posição e encolhe o envio.
  const compacto = (_chave, valor) => {
    if (ArrayBuffer.isView(valor)) valor = Array.from(valor);
    return typeof valor === "number" ? Math.round(valor * 1000) / 1000 : valor;
  };

  const gerenciador = () => app?.pdfViewer?._layerProperties?.annotationEditorUIManager || null;

  /* O traço à mão fica numa "sessão de desenho" que o PDF.js só fecha quando se troca de
   * ferramenta: até lá ele não é anotação e não seria guardado. `tudo` (ao sair da página)
   * fecha também a nota em edição. */
  let ultimoToque = 0;
  let botaoApertado = false;
  let ultimaAcao = 0; // o último clique ou tecla dentro do documento
  function confirmarDesenho(tudo) {
    const ui = gerenciador();
    if (!ui) return;
    try {
      if (tudo) ui.commitOrRemove();
      for (let i = 0; i < app.pdfViewer.pagesCount; i++) {
        app.pdfViewer.getPageView(i)?.annotationEditorLayer?.annotationEditorLayer?.commitOrRemove?.();
      }
    } catch (erro) {
      console.warn("anotacoes: não foi possível fechar o desenho", erro);
    }
  }

  /* As anotações que estão na tela: uid → JSON. `null` = em edição agora, fica para depois. */
  function naTela() {
    const ui = gerenciador();
    const vivas = new Map();
    for (let p = 0; ui && p < app.pdfViewer.pagesCount; p++) {
      for (const ed of ui.getEditors(p)) {
        if (ed.deleted || ed.isEmpty?.()) continue;
        let s = null;
        try {
          // o formato de copiar e colar, feito para ser recriado; o realce não se deixa copiar
          // (devolve null) e vai no formato de gravar no PDF, que o PDF.js também lê
          s = ed.serialize(true) || ed.serialize(false);
        } catch {
          /* em edição */
        }
        if (s && !TIPOS.has(s.annotationType)) continue;
        if (!uids.has(ed)) uids.set(ed, novoUid());
        vivas.set(uids.get(ed), s && JSON.stringify(s, compacto));
      }
    }
    return vivas;
  }

  /* Logo depois de recriar, o PDF.js pode arredondar a anotação de outro jeito: sem clique nem
   * tecla do militar, isso não é mudança. */
  function soArredondamento(uid) {
    const em = recriadaEm.get(uid);
    if (em === undefined) return false;
    if (ultimaAcao < em && Date.now() - em < 5000) return true;
    recriadaEm.delete(uid);
    return false;
  }

  function diferenca() {
    const vivas = naTela();
    const m = { novas: {}, mudadas: {}, apagadas: [] };
    for (const [uid, json] of vivas) {
      const antes = noServidor.get(uid);
      if (json === null || json === antes) continue;
      if (antes === undefined) m.novas[uid] = json;
      else if (soArredondamento(uid)) noServidor.set(uid, json);
      else m.mudadas[uid] = json;
    }
    m.apagadas = [...noServidor.keys()].filter((uid) => !vivas.has(uid));
    marcas.anotacoes = String(vivas.size);
    return Object.keys(m.novas).length || Object.keys(m.mudadas).length || m.apagadas.length
      ? m
      : null;
  }

  function corpoDe(m) {
    const objetos = (x) =>
      Object.fromEntries(Object.entries(x).map(([uid, json]) => [uid, JSON.parse(json)]));
    return JSON.stringify({
      doc,
      fingerprint: app.pdfDocument.fingerprints?.[0] || "",
      novas: objetos(m.novas),
      mudadas: objetos(m.mudadas),
      apagadas: m.apagadas,
    });
  }

  function confirmar(m) {
    for (const [uid, json] of [...Object.entries(m.novas), ...Object.entries(m.mudadas)]) {
      noServidor.set(uid, json);
    }
    for (const uid of m.apagadas) noServidor.delete(uid);
    marcas.anotacoesGuardadas = String(noServidor.size);
  }

  let enviando = false;
  let esperarAte = 0;
  /* Devolve true se, ao sair, algo pode se perder: grande demais e sem lugar para a cópia. */
  function salvar(saindo = false) {
    if (!app?.pdfDocument || !gerenciador()) return false;
    if (!saindo && (enviando || Date.now() < esperarAte)) return false;
    // parado há 3 s, sem botão apertado: o desenho em curso vira anotação e é guardado
    if (saindo || (!botaoApertado && Date.now() - ultimoToque > 3000)) confirmarDesenho(saindo);
    const m = diferenca();
    if (!m) return false;
    const corpo = corpoDe(m);
    const grande = new Blob([corpo]).size > LIMITE_AO_SAIR;
    const copia = saindo ? reservar(corpo) : null;
    enviando = true;
    pedir("anotacoes", { method: "PUT", body: corpo, keepalive: saindo && !grande })
      .then(
        () => {
          confirmar(m);
          liberar(copia);
        },
        () => {
          esperarAte = Date.now() + TENTAR_DE_NOVO;
          avisar("As últimas anotações ainda não foram guardadas. Tentando de novo…");
        },
      )
      .finally(() => (enviando = false));
    return saindo && grande && !copia;
  }

  async function restaurar(paginaView) {
    const idx = paginaView.id - 1;
    if (restauradas.has(idx)) return;
    restauradas.add(idx);
    await guardadas;
    const camada = paginaView.annotationEditorLayer?.annotationEditorLayer;
    if (!camada) return void restauradas.delete(idx); // a página saiu da tela: na próxima vez
    for (const { uid, dados } of pendentes.get(idx) || []) {
      try {
        const ed = await camada.deserialize(dados);
        if (!ed) continue;
        uids.set(ed, uid);
        noServidor.set(uid, JSON.stringify(dados));
        recriadaEm.set(uid, Date.now());
        camada.add(ed);
      } catch (erro) {
        console.warn("anotacoes: não foi possível recriar uma anotação", erro);
      }
    }
    pendentes.delete(idx);
    marcas.anotacoesRestauradas = String(restauradas.size);
  }

  document.addEventListener("webviewerloaded", (evento) => {
    const janela = evento.detail?.source;
    if (!janela || janela !== quadro.contentWindow) return;
    app = janela.PDFViewerApplication;
    app.initializedPromise.then(() => {
      // O que é anotado é guardado aqui: o PDF.js não precisa perguntar nada ao sair.
      app._hasChanges = () => false;
      app.eventBus.on("annotationeditorlayerrendered", (e) => e.source && restaurar(e.source));
      app.eventBus.on(
        "pagesinit",
        async () => {
          const agora = app.pdfDocument?.fingerprints?.[0];
          const { fingerprints } = await guardadas;
          if (agora && fingerprints.some((x) => x !== agora)) {
            avisar(
              "Este documento mudou desde que foi anotado (revisão nova?): confira a posição das anotações.",
            );
            marcas.anotacoesOutraVersao = "1";
          }
        },
        { once: true },
      );
      setInterval(salvar, 1500);
      // Com uma ferramenta aberta, a sessão não vence entre um traço e a saída da página.
      setInterval(() => {
        if (app.pdfViewer.annotationEditorMode > 0) tentarRefresh().catch(() => {});
      }, RENOVAR);

      const d = janela.document;
      const tocou = () => (ultimoToque = Date.now());
      for (const tipo of ["pointerdown", "pointermove", "keydown"]) {
        d.addEventListener(tipo, tocou, { capture: true, passive: true });
      }
      for (const tipo of ["pointerdown", "pointerup", "keydown"]) {
        d.addEventListener(tipo, () => (ultimaAcao = Date.now()), { capture: true, passive: true });
      }
      d.addEventListener("pointerdown", () => (botaoApertado = true), { capture: true });
      d.addEventListener("pointerup", () => (botaoApertado = false), { capture: true });
    });
  });

  // Antes de o navegador pedir a próxima página, enquanto o acesso desta ainda vale.
  window.addEventListener("beforeunload", (e) => {
    if (salvar(true)) e.preventDefault();
  });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") salvar(true);
  });
})();
