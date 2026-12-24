/* Atualização dos manuais (só Administrador, Inspetor e Encarregado), em Manuais → Atualizar e
 * em Configurações.
 *
 *   1. a pasta escolhida vira uma lista de nomes e tamanhos, enviada com os poucos XML e TXT
 *      que dizem a revisão de cada manual: o servidor responde o que muda;
 *   2. confirmado, os arquivos dos manuais marcados seguem em lotes, um por vez;
 *   3. o servidor confere, troca e relê o acervo fora desta página, que só acompanha.
 */
(() => {
  "use strict";

  const API = "/manuais/api/";
  const ARQUIVOS_POR_LOTE = 200;
  const TENTATIVAS = 5;
  const INTERVALO = 1500;
  const TELA = "/manuais/atualizar"; // onde fica o resultado
  const DISCO = {
    Program: "Program (manutenção)",
    Program_Operational: "Program_Operational (operacional)",
  };
  const SITUACAO = {
    novo: "Novo",
    mais_recente: "Revisão mais nova",
    igual: "Igual",
    mais_antigo: "Revisão mais antiga",
    diferente: "Diferente, sem data para comparar",
  };
  const PASSO = {
    recebendo: "Recebendo os arquivos",
    iniciando: "Começando",
    aguardando: "Esperando outra leitura do acervo terminar",
    conferindo: "Conferindo e trocando",
    lendo: "Lendo os documentos para a busca",
    ligando: "Refazendo os links entre os manuais",
    copiando: "Copiando para o R2",
  };

  const $ = (seletor) => document.querySelector(seletor);
  const quadro = $("#em-curso");
  const secao = $("#escolher");
  const campo = $("#pasta");
  const recado = $("#escolha-aviso");
  const plano = $("#plano");
  const botaoIniciar = plano.querySelector("[data-iniciar]");
  const cancelar = quadro.querySelector("[data-cancelar]");
  const esperar = (ms) => new Promise((pronto) => setTimeout(pronto, ms));

  const numero = (n) => n.toLocaleString("pt-BR");
  const mb = (n) => (n < 1048576 ? "menos de 1 MB" : `${numero(Math.round(n / 1048576))} MB`);

  let arquivos = []; // os da pasta escolhida; a posição identifica cada um
  let comparacao = null;
  let enviando = null; // id do envio feito por esta aba

  // ---------------------------------------------------------------- escolha

  /* O conteúdo destes diz a revisão, o nome e a categoria (origem.precisa_do_conteudo). */
  function dizRevisao(caminho) {
    const corte = caminho.lastIndexOf("/");
    const pasta = caminho.slice(0, corte);
    const nome = caminho.slice(corte + 1);
    return (
      /^ADM_.*PUB\.xml$/i.test(nome) ||
      /^(manual_details|manual_type|ALXapplicability_control|treeview_titles)\.xml$/i.test(nome) ||
      (/\.txt$/i.test(nome) && /version$/i.test(pasta))
    );
  }

  function pastaEmFormulario() {
    const corpo = new FormData();
    const lista = arquivos.map((a) => [a.webkitRelativePath, a.size, a.lastModified / 1000]);
    corpo.append("lista", new Blob([JSON.stringify(lista)]), "lista.json");
    arquivos.forEach((a, i) => {
      if (dizRevisao(a.webkitRelativePath)) corpo.append("textos", a, String(i));
    });
    return corpo;
  }

  campo.addEventListener("change", async () => {
    arquivos = [...campo.files];
    campo.value = "";
    if (!arquivos.length) return;
    campo.disabled = true;
    recado.textContent = "Comparando com o acervo…";
    try {
      comparacao = await apiFetch(API + "atualizacao/comparar", {
        method: "POST",
        body: pastaEmFormulario(),
      });
      recado.textContent = "";
      mostrarPlano();
    } catch (erro) {
      recado.textContent = erro.message;
    } finally {
      campo.disabled = false;
    }
  });

  // ---------------------------------------------------------------- plano

  function elemento(tag, texto, classe) {
    const el = document.createElement(tag);
    if (texto) el.textContent = texto;
    if (classe) el.className = classe;
    return el;
  }

  function mostrarPlano() {
    const { manuais, avisos, discos } = comparacao;
    const disco = plano.querySelector("[data-disco]");
    disco.textContent = `DVD identificado: ${discos.map((d) => DISCO[d]).join(" e ")}.`;
    disco.hidden = !discos.length;
    const corpo = plano.querySelector("tbody");
    corpo.replaceChildren();
    for (const m of [...manuais].sort((a, b) => b.marcado - a.marcado)) {
      const linha = elemento("tr");
      const marca = elemento("input");
      marca.type = "checkbox";
      marca.value = m.nome;
      marca.checked = m.marcado;
      marca.id = `m-${m.pasta}`;
      const alvo = elemento("label", "", "marca");
      alvo.append(marca, elemento("span", `Atualizar ${m.pasta}`, "oculto"));
      const caixa = elemento("td");
      caixa.append(alvo);
      const nome = elemento("td");
      nome.append(elemento("strong", m.pasta));
      if (m.descricao) nome.append(elemento("br"), m.descricao);
      const situacao = elemento("td", SITUACAO[m.situacao]);
      linha.dataset.situacao = m.situacao;
      linha.append(
        caixa,
        nome,
        situacao,
        elemento("td", m.de || "—"),
        elemento("td", m.para),
        elemento("td", mb(m.bytes), "num"),
      );
      corpo.append(linha);
    }
    const lista = plano.querySelector("[data-avisos]");
    lista.replaceChildren(...avisos.map((a) => elemento("li", a)));
    lista.hidden = !avisos.length;
    secao.hidden = true;
    plano.hidden = false;
    somar();
    plano.scrollIntoView({ block: "nearest" });
  }

  const marcados = () => {
    const nomes = new Set([...plano.querySelectorAll("input:checked")].map((x) => x.value));
    return comparacao.manuais.filter((m) => nomes.has(m.nome));
  };

  function somar() {
    const escolhidos = marcados();
    const total = escolhidos.reduce((soma, m) => soma + m.bytes, 0);
    const n = escolhidos.length;
    const cabe = total <= comparacao.livre;
    const resumo = plano.querySelector("[data-resumo]");
    if (!cabe) {
      resumo.textContent = `Os marcados somam ${mb(total)} e o disco do servidor só tem ${mb(comparacao.livre)} livres.`;
    } else if (n) {
      resumo.textContent = `${n} de ${comparacao.manuais.length} manuais marcados, ${mb(total)}. A edição que sai fica guardada para consulta.`;
    } else if (comparacao.manuais.some((m) => m.marcado)) {
      resumo.textContent = "Nenhum manual marcado.";
    } else {
      resumo.textContent = "Nada mais novo nesta pasta. Marque um manual se quiser trocá-lo mesmo assim.";
    }
    botaoIniciar.textContent = n === 1 ? "Atualizar 1 manual" : `Atualizar ${n} manuais`;
    botaoIniciar.disabled = !n || !cabe;
  }

  plano.addEventListener("change", somar);

  function voltarAoInicio() {
    plano.hidden = true;
    secao.hidden = false;
    comparacao = null;
  }
  plano.querySelector("[data-desistir]").addEventListener("click", voltarAoInicio);

  // ---------------------------------------------------------------- envio

  /* Lotes de até `limite` bytes: muitos arquivos pequenos juntos, um grande em pedaços. */
  function* lotes(posicoes, limite) {
    let pedacos = [];
    let dados = [];
    let tamanho = 0;
    for (const posicao of posicoes) {
      const arquivo = arquivos[posicao];
      for (let inicio = 0; inicio < arquivo.size; ) {
        const n = Math.min(arquivo.size - inicio, limite - tamanho);
        pedacos.push([posicao, inicio, n]);
        dados.push(arquivo.slice(inicio, inicio + n));
        inicio += n;
        tamanho += n;
        if (tamanho >= limite || pedacos.length >= ARQUIVOS_POR_LOTE) {
          yield { pedacos, dados };
          pedacos = [];
          dados = [];
          tamanho = 0;
        }
      }
    }
    if (pedacos.length) yield { pedacos, dados };
  }

  /* Repete quando a rede falha; uma recusa do servidor encerra o envio. */
  async function enviarLote(id, lote) {
    for (let vez = 1; ; vez++) {
      const corpo = new FormData();
      corpo.append("pedacos", JSON.stringify(lote.pedacos));
      corpo.append("dados", new Blob(lote.dados), "lote");
      try {
        return await apiFetch(`${API}atualizacao/${id}/partes`, { method: "POST", body: corpo });
      } catch (erro) {
        if (!(erro instanceof TypeError) || vez >= TENTATIVAS || enviando !== id) throw erro;
        await esperar(2000 * vez);
      }
    }
  }

  plano.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const escolhidos = marcados();
    botaoIniciar.disabled = true;
    let envio;
    try {
      const corpo = pastaEmFormulario();
      corpo.append("manuais", JSON.stringify(escolhidos.map((m) => m.nome)));
      corpo.append("de", arquivos[0].webkitRelativePath.split("/")[0]);
      envio = await apiFetch(API + "atualizacao", { method: "POST", body: corpo });
    } catch {
      botaoIniciar.disabled = false; // apiFetch já avisou
      return;
    }
    enviando = envio.id;
    const total = escolhidos.reduce((soma, m) => soma + m.bytes, 0);
    voltarAoInicio();
    mostrar({ id: envio.id, estado: "recebendo", feitos: 0, total });
    try {
      for (const lote of lotes(envio.arquivos, envio.lote)) {
        if (enviando !== envio.id) return; // cancelado
        mostrar({ id: envio.id, estado: "recebendo", ...(await enviarLote(envio.id, lote)) });
      }
      const operacao = await apiFetch(`${API}atualizacao/${envio.id}/concluir`, { method: "POST" });
      enviando = null;
      arquivos = [];
      acompanhar(operacao);
    } catch (erro) {
      if (enviando !== envio.id) return;
      enviando = null;
      try {
        await apiFetch(`${API}atualizacao/${envio.id}/cancelar`, { method: "POST" });
      } catch {
        /* sem rede: o servidor descarta o envio parado depois de meia hora */
      }
      quadro.hidden = true;
      secao.hidden = false;
      recado.textContent = `O envio parou e nada foi trocado. ${erro.message}`;
    }
  });

  window.addEventListener("beforeunload", (evento) => {
    if (enviando) evento.preventDefault();
  });

  cancelar.addEventListener("click", async () => {
    cancelar.disabled = true;
    const id = cancelar.dataset.id;
    enviando = null;
    try {
      await apiFetch(`${API}atualizacao/${id}/cancelar`, { method: "POST" });
      location.reload();
    } catch {
      cancelar.disabled = false;
    }
  });

  // ---------------------------------------------------------------- andamento

  function mostrar(operacao) {
    const { estado, feitos, total, manual, usuario } = operacao;
    const bytes = estado === "recebendo";
    quadro.hidden = false;
    secao.hidden = true;
    quadro.querySelector("[data-titulo]").textContent = enviando
      ? "Enviando os manuais. Não feche esta página"
      : usuario
        ? `Em andamento, por ${usuario.nome}`
        : "Em andamento";
    const quanto = !total ? "" : bytes ? `: ${mb(feitos)} de ${mb(total)}` : `: ${numero(feitos)} de ${numero(total)}`;
    quadro.querySelector("[data-passo]").textContent =
      (PASSO[estado] || estado) + (manual ? ` (${manual})` : "") + quanto;
    const barra = quadro.querySelector("progress");
    if (total) barra.value = feitos / total;
    else barra.removeAttribute("value");
    cancelar.hidden = !bytes;
    cancelar.dataset.id = operacao.id;
    for (const botao of document.querySelectorAll("[data-acao]")) botao.disabled = true;
  }

  async function acompanhar(operacao) {
    mostrar(operacao);
    for (let erros = 0; ; ) {
      await esperar(INTERVALO * (1 + erros));
      try {
        const { em_curso } = await apiFetch(API + "atualizacao");
        erros = 0;
        if (!em_curso) {
          // o resultado está em "Últimas atualizações"
          return location.pathname === TELA ? location.reload() : location.assign(TELA + "#feitas");
        }
        mostrar(em_curso);
      } catch {
        erros = Math.min(erros + 1, 10);
      }
    }
  }

  if (quadro.dataset.operacao) {
    acompanhar(JSON.parse(quadro.dataset.operacao));
  } else if (location.pathname !== TELA) {
    apiFetch(API + "atualizacao")
      .then(({ em_curso }) => em_curso && acompanhar(em_curso))
      .catch(() => {}); // sem resposta agora: escolher a pasta avisa se houver outra em curso
  }

  // ---------------------------------------------------------------- botões

  /* true no primeiro clique, que só pergunta: vale por 5 segundos. */
  function falta(botao) {
    if (!botao.dataset.confirmar || botao.classList.contains("armado")) return false;
    const antes = botao.textContent;
    botao.textContent = botao.dataset.confirmar;
    botao.classList.add("armado");
    setTimeout(() => {
      botao.textContent = antes;
      botao.classList.remove("armado");
    }, 5000);
    return true;
  }

  for (const botao of document.querySelectorAll("[data-acao]")) {
    botao.addEventListener("click", async () => {
      if (falta(botao)) return;
      const { acao } = botao.dataset;
      const { pasta, guardado } = botao.closest("[data-pasta]")?.dataset || {};
      botao.disabled = true;
      try {
        if (acao === "apagar") {
          const qual = new URLSearchParams({ guardado, pasta });
          await apiFetch(`${API}guardados?${qual}`, { method: "DELETE" });
          location.reload();
        } else {
          const body = pasta ? { pasta, guardado } : undefined;
          acompanhar(await apiFetch(`${API}acervo/${acao}`, { method: "POST", body }));
          quadro.scrollIntoView({ block: "center" });
        }
      } catch {
        botao.disabled = false;
      }
    });
  }
})();
