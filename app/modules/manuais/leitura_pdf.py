"""Leitura de PDF do módulo de manuais. Só este arquivo conhece as bibliotecas.

O programa de origem (`manuais-a29`) usa o PyMuPDF, de licença AGPL, que não entra no SAA29
(ADR-004, ADR-006). Aqui cada tarefa usa uma biblioteca de licença permissiva:

- `pikepdf` (MPL-2.0): estrutura do arquivo — links e destinos nomeados;
- `pypdfium2` (Apache-2.0/BSD-3): texto das páginas;
- `pdfplumber` (MIT): tabelas dos índices do FIM.

As coordenadas são as do PDF: origem embaixo, à esquerda.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pikepdf
import pypdfium2

# O PDFium não aceita duas chamadas ao mesmo tempo no mesmo processo.
_trava_pdfium = threading.Lock()

_ESPACOS = re.compile(r"\s+")
# O PDFium troca o hífen do fim da linha por U+FFFE e junta as duas partes.
_HIFEN_DE_QUEBRA = "\ufffe"


class PdfProtegido(Exception):
    """O PDF pede senha para abrir."""


@dataclass(frozen=True, slots=True)
class LinkBruto:
    """Ação GoToR ou Launch, como escrita no PDF."""

    pagina: int  # 1 = primeira
    area: tuple[float, float, float, float]  # x0, y0, x1, y1
    tipo: str  # /GoToR | /Launch
    arquivo: str
    destino: str | None  # destino nomeado
    pagina_alvo: int | None  # destino por número de página: índice a partir de 0


def abrir(caminho: str | Path) -> pikepdf.Pdf:
    try:
        return pikepdf.open(caminho)
    except pikepdf.PasswordError as erro:
        raise PdfProtegido() from erro


def _arquivo_da_acao(acao: pikepdf.Object) -> str | None:
    """/F em texto simples ou em dicionário de arquivo; no Launch antigo, dentro de /Win."""
    f = acao.get("/F")
    if f is None and isinstance(acao.get("/Win"), pikepdf.Dictionary):
        f = acao["/Win"].get("/F")
    if isinstance(f, pikepdf.Dictionary):
        f = f.get("/F") or f.get("/UF")
    return str(f) if isinstance(f, pikepdf.String) and str(f) else None


def _destino_da_acao(destino: pikepdf.Object | None) -> tuple[str | None, int | None]:
    """/D de um GoToR → (nome, None) ou (None, índice da página)."""
    if isinstance(destino, pikepdf.Array):  # [página /Fit]
        primeiro = destino[0] if len(destino) else 0
        return None, int(primeiro) if isinstance(primeiro, int) else 0
    if isinstance(destino, pikepdf.Name):
        return str(destino)[1:] or None, None
    if isinstance(destino, pikepdf.String):
        return str(destino) or None, None
    return None, None


def links_para_arquivos(doc: pikepdf.Pdf) -> Iterator[LinkBruto]:
    """Links que saem do PDF para outro arquivo, na ordem das páginas."""
    for numero, pagina in enumerate(doc.pages, 1):
        for nota in pagina.obj.get("/Annots") or []:
            if not isinstance(nota, pikepdf.Dictionary) or nota.get("/Subtype") != "/Link":
                continue
            acao = nota.get("/A")
            if not isinstance(acao, pikepdf.Dictionary):
                continue
            tipo = str(acao.get("/S"))
            if tipo not in ("/GoToR", "/Launch"):
                continue
            arquivo = _arquivo_da_acao(acao)
            if arquivo is None:
                continue
            destino, pagina_alvo = (
                _destino_da_acao(acao.get("/D")) if tipo == "/GoToR" else (None, None)
            )
            x0, y0, x1, y1 = (float(v) for v in nota["/Rect"])
            area = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
            yield LinkBruto(numero, area, tipo, arquivo, destino, pagina_alvo)


def destinos_nomeados(
    caminho: str | Path,
) -> tuple[int, dict[str, tuple[int, float | None, float | None]]]:
    """(número de páginas, {nome: (página, x, y)}). x e y só existem no destino /XYZ."""
    with abrir(caminho) as doc:
        numero_da_pagina = {p.obj.objgen: n for n, p in enumerate(doc.pages, 1)}
        pares: list[tuple[str, pikepdf.Object]] = []
        nomes = doc.Root.get("/Names")
        if isinstance(nomes, pikepdf.Dictionary) and "/Dests" in nomes:
            pares += pikepdf.NameTree(nomes["/Dests"]).items()
        antigos = doc.Root.get("/Dests")  # forma do PDF 1.1
        if isinstance(antigos, pikepdf.Dictionary):
            pares += [(nome[1:], destino) for nome, destino in antigos.items()]

        achados: dict[str, tuple[int, float | None, float | None]] = {}
        for nome, destino in pares:
            if isinstance(destino, pikepdf.Dictionary):
                destino = destino.get("/D")
            if not isinstance(destino, pikepdf.Array) or not len(destino):
                continue
            alvo = destino[0]
            pagina = (
                numero_da_pagina.get(alvo.objgen)
                if isinstance(alvo, pikepdf.Dictionary)
                else alvo + 1 if isinstance(alvo, int) else None
            )
            if not pagina or pagina < 1:
                continue
            x = y = None
            if len(destino) >= 4 and destino[1] == "/XYZ":
                x, y = (None if v is None else float(v) for v in (destino[2], destino[3]))
            achados[str(nome)] = (pagina, x, y)
        return len(numero_da_pagina), achados


def textos_das_paginas(caminho: str | Path) -> list[str]:
    """Texto corrido de cada página, com os espaços compactados."""
    with _trava_pdfium:
        doc = pypdfium2.PdfDocument(caminho)
        try:
            textos = []
            for pagina in doc:
                camada = pagina.get_textpage()
                bruto = camada.get_text_range().replace(_HIFEN_DE_QUEBRA, "-")
                textos.append(_ESPACOS.sub(" ", bruto).strip())
                camada.close()
                pagina.close()
            return textos
        finally:
            doc.close()


def _celulas_com_as_abertas(tabela) -> list[list[tuple | None]]:
    """As células de cada linha, com as que o pdfplumber descarta por falta de borda.

    Uma célula mesclada que continua na página seguinte não tem a borda de baixo. Ela vai da
    primeira linha sem célula até a próxima célula da coluna, e fica na primeira linha.
    """
    linhas = [list(linha.cells) for linha in tabela.rows]
    for coluna in range(len(linhas[0])):
        modelo = next(linha[coluna] for linha in linhas if linha[coluna])
        coberto_ate = tabela.bbox[1]
        aberta: int | None = None
        for i, linha in enumerate(tabela.rows):
            topo, fundo = linha.bbox[1], linha.bbox[3]
            if linhas[i][coluna]:
                coberto_ate = linhas[i][coluna][3]
                aberta = None
            elif topo >= coberto_ate - 1:
                if aberta is None:
                    aberta = i
                    linhas[i][coluna] = (modelo[0], topo, modelo[2], fundo)
                else:
                    x0, y0, x1, _ = linhas[aberta][coluna]
                    linhas[aberta][coluna] = (x0, y0, x1, fundo)
    return linhas


def tabelas(caminho: str | Path) -> Iterator[tuple[int, list[list[str]]]]:
    """(página, linhas de células) de cada tabela com bordas."""
    import pdfplumber  # pesado, e só a leitura do FIM precisa dele

    with pdfplumber.open(caminho) as doc:
        for numero, pagina in enumerate(doc.pages, 1):

            def texto(celula: tuple | None, pagina=pagina) -> str:
                if celula is None:
                    return ""
                return " ".join((pagina.crop(celula, strict=False).extract_text() or "").split())

            for tabela in pagina.find_tables():
                yield numero, [[texto(c) for c in linha] for linha in _celulas_com_as_abertas(tabela)]
            pagina.close()
