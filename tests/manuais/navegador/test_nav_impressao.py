"""Impressão no Chrome, com o rodapé de cópia não controlada."""

import re

import fabrica_pdf as f

from app.modules.manuais.config import AVISO_IMPRESSAO

B = "/manuais/doc/" + f.DOC_B

GRAVAR = """() => {
  const j = document.getElementById('quadro').contentWindow;
  j.__rodapes = [];
  new j.MutationObserver(ms => { for (const m of ms) for (const n of m.addedNodes)
      if (n.classList && n.classList.contains('printedPage')) {
        j.__imagens = (j.__imagens || []).concat(n.querySelector('img'));
        const r = n.querySelector('.rodape-impressao');
        j.__rodapes.push(r ? r.textContent : null);
      } })
    .observe(j.document.getElementById('printContainer'), {childList: true});
}"""


def _imprimir(pagina, como):
    pagina.evaluate(GRAVAR)
    como()
    pagina.wait_for_function(
        "() => document.getElementById('quadro').contentWindow.__rodapes.length === 5",
        timeout=20000,
    )
    return pagina.evaluate("() => document.getElementById('quadro').contentWindow.__rodapes")


def test_f20_cada_pagina_impressa_leva_o_rodape(pagina, servidor):
    pagina.goto(servidor + B)
    pagina.wait_for_selector("html[data-pronto='1']")
    assert pagina.get_attribute("html", "data-rodape-impressao") == "1"
    v = pagina.frame_locator("#quadro")
    rodapes = _imprimir(pagina, lambda: v.locator("#printButton").click())
    # A imagem de cada página carregou mesmo (a CSP não aceita blob:). O PDF.js só imprime depois
    # disso, mas o quadro da página entra antes da imagem: por isso a espera.
    pagina.wait_for_function(
        "() => { const i = document.getElementById('quadro').contentWindow.__imagens;"
        " return i.length === 5 && i.every((x) => x.complete && x.naturalWidth > 0"
        " && x.src.startsWith('data:image/png')); }"
    )
    padrao = re.compile(
        re.escape(AVISO_IMPRESSAO)
        + r" · MAN B · TSN 7 · 15/03/2019 · DOC_B1\.PDF · impresso em "
        + r"\d\d/\d\d/\d{4} \d\d:\d\d · página (\d) de 5"
    )
    assert [int(padrao.fullmatch(t).group(1)) for t in rodapes] == [1, 2, 3, 4, 5]
    assert len({t.split(" · página")[0] for t in rodapes}) == 1  # a mesma hora em todas


def test_ctrl_p_na_barra_imprime_o_documento(pagina, servidor):
    pagina.goto(servidor + B)
    pagina.wait_for_selector("html[data-pronto='1']")
    pagina.locator(".barra .rev").click()  # foco fora da moldura do PDF
    rodapes = _imprimir(pagina, lambda: pagina.keyboard.press("ControlOrMeta+p"))
    assert all(t and t.startswith(AVISO_IMPRESSAO) for t in rodapes)
