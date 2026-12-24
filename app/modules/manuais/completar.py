"""Completa um manual com os documentos que o sumário dele cita e a mídia não trouxe.

A mídia de 2020 do SSM veio com 91 dos 205 desenhos do sumário. Os que faltam continuam
válidos, porque o sumário os lista como não eliminados: entram os da revisão anterior, no
lugar normal deles. Ao lado de cada um fica `<nome>.anterior`, com a revisão de onde veio, que
as telas e a impressão mostram. Quando chegar uma mídia com o desenho, vale o que veio nela,
porque a troca é sempre da pasta inteira.

Só entra o que o sumário em uso cita. Um documento que saiu do sumário foi retirado pela
Embraer e não volta.
"""

from __future__ import annotations

import re
import shutil
from collections.abc import Iterable
from pathlib import Path, PurePosixPath

from . import catalogo, extracao, leitura_pdf

# "SSM1748_21-00-80-102.PDF" → ("21-00-80", 102); "AMM1651_21-00-00.PDF" → ("21-00-00", None)
Chave = tuple[str, int | None]
_NOME = re.compile(r"(?<![\d-])(\d\d-\d\d-\d\d)(?:-(\d{1,3}))?\.pdf$", re.IGNORECASE)
# No sumário: "21-00-80 U Nov 21/18 TÍTULO Page 101, Sheet 1 U Nov 21/18 EFETIVIDADE: …".
_ITEM = re.compile(
    r"(?<![\d-])(\d\d-\d\d-\d\d) ([URND])\b|\bPage (\d+), Sheet \d+ ([URND])\b"
)
ELIMINADO = "D"


def chave(nome: str) -> Chave | None:
    """O que identifica o documento no sumário, tirado do nome do arquivo."""
    m = _NOME.search(nome)
    return (m[1], int(m[2]) if m[2] else None) if m else None


def _raiz_do_nome(caminho: str) -> str:
    return str(PurePosixPath(caminho).with_suffix("")).lower()


def sem_os_completados(itens: dict[str, int]) -> dict[str, int]:
    """A listagem de um manual só com o que veio na mídia dele."""
    marcados = {_raiz_do_nome(c) for c in itens if c.lower().endswith(catalogo.EXT_ANTERIOR)}
    return {c: n for c, n in itens.items() if _raiz_do_nome(c) not in marcados} if marcados else itens


def que_faltam(atual: Iterable[str], anterior: Iterable[str]) -> set[str]:
    """Os arquivos da revisão anterior que podem completar a atual, só pelos nomes."""
    tem = {chave(c) for c in atual}
    anterior = list(anterior)
    raizes = {_raiz_do_nome(c) for c in anterior if chave(c) not in tem | {None}}
    return {c for c in anterior if _raiz_do_nome(c) in raizes}


def citados(pasta: Path) -> set[Chave]:
    """Os documentos que os sumários do manual listam, menos os eliminados."""
    lista: set[Chave] = set()
    for sumario in sorted(pasta.rglob("*TOC*")):
        if sumario.suffix.lower() != ".pdf":
            continue
        try:
            paginas = leitura_pdf.textos_das_paginas(sumario)
        except Exception:  # noqa: S112 (sumário ilegível: nada a completar por ele)
            continue
        codigo = None  # um item pode continuar na página seguinte
        for m in (m for texto in paginas for m in _ITEM.finditer(texto)):
            if m[1]:
                codigo = m[1]
                if m[2] != ELIMINADO:
                    lista.add((codigo, None))
            elif codigo and m[4] != ELIMINADO:
                lista.add((codigo, int(m[3])))
    return lista


def _pdfs(pasta: Path) -> dict[Chave, Path]:
    achados: dict[Chave, Path] = {}
    for p in sorted(pasta.rglob("*")):
        k = chave(p.name)
        if k and not p.name.startswith("."):
            achados.setdefault(k, p)
    return achados


def _integro(pdf: Path) -> bool:
    with open(pdf, "rb") as arq:
        if b"%PDF" not in arq.read(1024):
            return False
    declarado = catalogo.ler_auxiliar(pdf).md5_declarado
    return not declarado or extracao.md5_do_arquivo(pdf).lower() == declarado


def _destino(pasta: Path, relativo: Path) -> Path:
    """O mesmo lugar na pasta nova, com o nome que as subpastas têm nela."""
    atual = pasta
    for parte in relativo.parts[:-1]:
        nomes = [p.name for p in atual.iterdir()] if atual.is_dir() else []
        atual = atual / next((n for n in nomes if n.lower() == parte.lower()), parte)
    return atual / relativo.name


def completar(pasta: Path, anteriores: Iterable[tuple[Path, str]]) -> tuple[list[str], int]:
    """Copia para `pasta` o que falta nela → (completados, citados que continuam faltando).

    `anteriores`: (pasta de uma revisão anterior, revisão dela), da mais nova para a mais
    antiga. Com a revisão vazia, só servem os documentos que já traziam a marca.
    """
    tem = _pdfs(pasta)
    candidatos: dict[Chave, tuple[Path, Path, str]] = {}
    marcados: dict[Chave, tuple[Path, Path, str]] = {}
    for origem, revisao in anteriores:
        for k, pdf in _pdfs(origem).items():
            if k in tem:
                continue
            marca = catalogo.revisao_anterior(pdf)
            if marca:  # já era de uma revisão mais antiga que a da pasta
                marcados.setdefault(k, (origem, pdf, marca))
            elif revisao:
                candidatos.setdefault(k, (origem, pdf, revisao))
    candidatos = marcados | candidatos
    if not candidatos:
        return [], 0  # não abre nenhum sumário à toa
    lista = citados(pasta)
    feitos = []
    for k in sorted(candidatos.keys() & lista, key=lambda k: (k[0], k[1] or 0)):
        origem, pdf, revisao = candidatos[k]
        if not _integro(pdf):
            continue
        alvo = _destino(pasta, pdf.relative_to(origem))
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pdf, alvo)
        for ext in (".xml", ".title"):
            aux = next((p for e in (ext, ext.upper()) if (p := pdf.with_suffix(e)).is_file()), None)
            if aux:
                shutil.copy2(aux, alvo.with_suffix(ext))
        alvo.with_suffix(catalogo.EXT_ANTERIOR).write_text(revisao, encoding="utf-8")
        tem[k] = alvo
        feitos.append(alvo.relative_to(pasta).as_posix())
    com_pagina = {codigo for codigo, pagina in lista if pagina is not None}
    codigos = {codigo for codigo, _ in tem}
    faltando = sum(
        (codigo, pagina) not in tem if pagina is not None
        else codigo not in com_pagina and codigo not in codigos
        for codigo, pagina in lista
    )
    return feitos, faltando
