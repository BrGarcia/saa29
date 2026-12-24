"""O que a etapa 2 da varredura tira de cada PDF (RN-09, RN-14): páginas, MD5, links de saída
e o texto de cada página, para a busca (RN-10).

Roda em processos separados (03-ARQUITETURA §6.3): as funções daqui só leem o arquivo e
devolvem dados simples. Nada é escrito em data/ e nenhum PDF vai para o índice — só o texto
extraído.
"""

from __future__ import annotations

import hashlib
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

from . import leitura_pdf


@dataclass(frozen=True, slots=True)
class LinkExtraido:
    """Um link que sai deste PDF para outro arquivo (ação GoToR ou Launch)."""

    pagina: int  # 1 = primeira
    area: tuple[float, float, float, float]  # x0, y0, x1, y1 em coordenadas do PDF (origem embaixo)
    arquivo: str  # como escrito no link, sem o fragmento (RN-12 resolve depois)
    destino: str | None  # destino nomeado, ou None
    pagina_alvo: int | None  # GoToR com número de página: índice a partir de 0


@dataclass
class Extraido:
    paginas: int | None = None
    md5: str | None = None
    links: list[LinkExtraido] = field(default_factory=list)
    # texto de cada página, na ordem (índice 0 = página 1), com os espaços compactados;
    # '' para página sem texto
    textos: list[str] = field(default_factory=list)
    erro: str | None = None  # E-02: o PDF não abriu ou não se deixou ler


def md5_do_arquivo(caminho: Path) -> str:
    """O MD5 que a Embraer declara para cada PDF: confere a cópia, não protege nada."""
    with open(caminho, "rb") as arq:
        return hashlib.file_digest(arq, "md5").hexdigest()


def _separar_destino(arquivo: str) -> tuple[str, str | None]:
    """'../X.PDF#nameddest=REF%2D1' → ('../X.PDF', 'REF-1'); sem fragmento → (arquivo, None)."""
    caminho, sep, fragmento = arquivo.partition("#")
    if not sep or not fragmento:
        return caminho, None
    if fragmento.lower().startswith("nameddest="):
        fragmento = fragmento[len("nameddest=") :]
    return caminho, urllib.parse.unquote(fragmento) or None


def _link(lk: leitura_pdf.LinkBruto, textos: dict[str, str]) -> LinkExtraido:
    arquivo, destino = _separar_destino(lk.arquivo)
    pagina_alvo = None
    if destino is None:
        destino, pagina_alvo = lk.destino, lk.pagina_alvo
    # Um diagrama de fiação tem dezenas de milhares de links para os mesmos poucos arquivos:
    # o mesmo objeto de texto para todos ocupa menos memória aqui e na volta do processo
    # (o pickle guarda objetos repetidos uma vez só) — NF-01.
    arquivo = textos.setdefault(arquivo, arquivo)
    if destino is not None:
        destino = textos.setdefault(destino, destino)
    area = tuple(round(v, 1) for v in lk.area)
    return LinkExtraido(lk.pagina, area, arquivo, destino, pagina_alvo)


def extrair(caminho: str | Path) -> Extraido:
    """Páginas, MD5, links de saída e texto de um PDF. Nunca levanta exceção (E-02, E-20)."""
    res = Extraido()
    try:
        res.md5 = md5_do_arquivo(Path(caminho))
    except OSError as erro:
        res.erro = f"não foi possível ler o arquivo: {erro.strerror or erro}"
        return res
    try:
        textos: dict[str, str] = {}
        with leitura_pdf.abrir(caminho) as doc:
            res.links = [_link(lk, textos) for lk in leitura_pdf.links_para_arquivos(doc)]
        res.textos = leitura_pdf.textos_das_paginas(caminho)
        res.paginas = len(res.textos)
    except leitura_pdf.PdfProtegido:
        res.erro = "PDF protegido por senha"
    except Exception as erro:  # PDF corrompido ou incompleto (cópia em andamento)
        res.erro = f"PDF ilegível: {type(erro).__name__}: {str(erro)[:120]}"
        res.paginas, res.links, res.textos = None, [], []
    return res
