"""O que a pasta escolhida traz: um CD, um pendrive, uma pasta `data` ou um manual só.

O navegador manda a lista dos arquivos (caminho, tamanho e data) e o conteúdo dos poucos XML e
TXT que dizem a revisão. Isso basta para comparar com o acervo sem enviar nenhum PDF.

Formatos aceitos:

    data      uma pasta com um manual em cada subpasta (o acervo, ou uma cópia dele);
    legado    a mídia original da Embraer, com Program/ e Program_Operational/. O mesmo manual
              aparece em até três gerações: vale a mais nova, inteira, sem misturar arquivos.
"""

from __future__ import annotations

import datetime as dt
import re
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from . import catalogo

# Gerações da mídia legada, da mais nova para a mais antiga → pasta dos version/<MANUAL>.txt
GERACOES = {
    "program/data/data-alx/data": None,
    "program/data": "program/version",
    "program_operational/data": "program_operational/version",
}
NAO_E_MANUAL = {"data-alx", catalogo.PASTA_VERSION}
# A mesma publicação com nome de pasta diferente entre gerações.
ALIAS = {"bo_314pt_0000": "bo_314pt"}
ARQUIVOS_DA_RAIZ = (
    "manual_details.xml",
    "manual_type.xml",
    "ALXapplicability_control.xml",
    "treeview_titles.xml",
)
IGNORAR = {"thumbs.db", "desktop.ini"}
MAX_ARQUIVOS = 100_000
_RESERVADO = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\..*)?$", re.IGNORECASE)


class OrigemInvalida(Exception):
    """A pasta escolhida não serve; a mensagem é mostrada a quem escolheu."""


@dataclass(frozen=True)
class Arquivo:
    indice: int  # posição na lista que o navegador mandou
    bytes: int
    mtime: float


@dataclass
class Fonte:
    """Um manual na pasta escolhida."""

    nome: str
    arquivos: dict[str, Arquivo]  # caminho dentro do manual → arquivo
    revisao: catalogo.Revisao
    version_txt: Arquivo | None = None

    @property
    def bytes(self) -> int:
        return sum(a.bytes for a in self.arquivos.values())

    def listagem(self) -> dict[str, int]:
        return {c.lower(): a.bytes for c, a in self.arquivos.items()}


@dataclass
class Origem:
    fontes: dict[str, Fonte] = field(default_factory=dict)
    raiz: dict[str, Arquivo] = field(default_factory=dict)  # XML da raiz, pelo nome
    raiz_xml: catalogo.Raiz = field(default_factory=lambda: catalogo.Raiz({}, {}))
    avisos: list[str] = field(default_factory=list)


def chave(nome: str) -> str:
    """O mesmo manual com nomes diferentes conta como um."""
    return ALIAS.get(nome.lower(), nome.lower())


def visivel(nome: str) -> bool:
    return not nome.startswith(".") and nome.lower() not in IGNORAR


def caminho_seguro(caminho: str) -> PurePosixPath | None:
    """O caminho relativo, ou None se não puder ser gravado sem risco dentro de uma pasta."""
    partes = [p for p in caminho.split("/") if p]
    for p in partes:
        if (
            p in (".", "..")
            or p != p.strip()
            or p.endswith(".")
            or _RESERVADO.match(p)
            or any(c in '<>:"\\|?*' or ord(c) < 32 for c in p)
        ):
            return None
    return PurePosixPath(*partes) if partes else None


def precisa_do_conteudo(caminho: str) -> bool:
    """Os arquivos de texto que o navegador manda junto com a lista."""
    pasta, _, nome = caminho.rpartition("/")
    return (
        bool(re.fullmatch(r"ADM_.*PUB\.xml", nome, re.IGNORECASE))
        or nome.lower() in {n.lower() for n in ARQUIVOS_DA_RAIZ}
        or (nome.lower().endswith(".txt") and pasta.lower().endswith("version"))
    )


# ----------------------------------------------------------------------------- leitura


class _Arvore:
    """A lista de arquivos, consultada como pastas."""

    def __init__(self, arquivos: dict[PurePosixPath, Arquivo]):
        self.arquivos = arquivos
        self.por_minuscula = {str(c).lower(): c for c in arquivos}
        self.filhos: dict[PurePosixPath, set[PurePosixPath]] = {}
        self.abaixo: dict[PurePosixPath, list[PurePosixPath]] = {}  # todos os arquivos da pasta
        for c in arquivos:
            pastas = list(c.parents)
            for pasta in pastas:
                self.abaixo.setdefault(pasta, []).append(c)
            for pasta, pai in zip(pastas[:-1], pastas[1:], strict=True):
                self.filhos.setdefault(pai, set()).add(pasta)
        self.com_pdf: set[PurePosixPath] = {
            p for c in arquivos if c.suffix.lower() == ".pdf" for p in c.parents
        }
        self.com_marca = {
            c.parent
            for c in arquivos
            if re.fullmatch(r"ADM_.*(PUB|TREE)\.xml", c.name, re.IGNORECASE)
        }

    def achar(self, caminho: PurePosixPath | str) -> PurePosixPath | None:
        return self.por_minuscula.get(str(caminho).lower())

    def pasta(self, base: PurePosixPath, relativo: str) -> PurePosixPath | None:
        """Subpasta de `base`, sem diferenciar maiúsculas."""
        atual = base
        for parte in relativo.split("/"):
            atual = next(
                (f for f in self.filhos.get(atual, ()) if f.name.lower() == parte), None
            )
            if atual is None:
                return None
        return atual

    def manuais(self, base: PurePosixPath) -> list[PurePosixPath]:
        return sorted(
            p
            for p in self.filhos.get(base, ())
            if p in self.com_pdf and p.name.lower() not in NAO_E_MANUAL
        )

    def bases(self) -> list[PurePosixPath]:
        """Onde o acervo pode estar: a pasta escolhida e até dois níveis abaixo dela."""
        nivel = [PurePosixPath(".")]
        todas = list(nivel)
        for _ in range(3):
            nivel = sorted(f for p in nivel for f in self.filhos.get(p, ()))
            todas += nivel
        return todas


def _montar_arvore(lista: Iterable[tuple[str, int, float]]) -> tuple[_Arvore, dict[int, str]]:
    arquivos: dict[PurePosixPath, Arquivo] = {}
    vistos: set[str] = set()
    caminhos: dict[int, str] = {}
    for indice, (caminho, tamanho, mtime) in enumerate(lista):
        if indice >= MAX_ARQUIVOS:
            raise OrigemInvalida("A pasta tem arquivos demais. Escolha a que traz os manuais.")
        caminhos[indice] = caminho
        if not all(visivel(p) for p in caminho.split("/") if p):
            continue
        seguro = caminho_seguro(caminho)
        if seguro is None or tamanho < 0:
            continue
        if str(seguro).lower() in vistos:
            raise OrigemInvalida(f"Dois arquivos com o mesmo nome: {caminho}")
        vistos.add(str(seguro).lower())
        arquivos[seguro] = Arquivo(indice, tamanho, mtime)
    return _Arvore(arquivos), caminhos


def _localizar(
    arvore: _Arvore, conhecidos: set[str]
) -> tuple[str, PurePosixPath, list[PurePosixPath]]:
    """(formato, pasta base, manuais). `conhecidos`: chaves dos manuais que o acervo já tem."""
    bases = arvore.bases()
    for base in bases:
        if any(arvore.pasta(base, g) for g in GERACOES):
            return "legado", base, []
    for base in bases:
        if base.name.lower() == "data" and arvore.manuais(base):
            return "data", base, arvore.manuais(base)
    raiz_xml = ("manual_details.xml", "manual_type.xml")
    for base in bases:
        manuais = arvore.manuais(base)
        if manuais and any(arvore.achar(base / n) for n in raiz_xml):
            return "data", base, manuais
        # Sem os XML da raiz, só entra o que tem marca da Embraer ou já existe no acervo:
        # uma pasta qualquer com PDFs não vira manual.
        manuais = [
            m for m in manuais if m in arvore.com_marca or chave(m.name) in conhecidos
        ]
        if manuais:
            return "data", base, manuais
    raise OrigemInvalida(
        "Não há manuais nesta pasta. Escolha o CD, o pendrive, a pasta data ou a pasta de um manual."
    )


def _fonte(
    arvore: _Arvore, pasta: PurePosixPath, version: PurePosixPath | None, textos: Path
) -> Fonte:
    arquivos = {
        "/".join(c.parts[len(pasta.parts) :]): arvore.arquivos[c] for c in arvore.abaixo[pasta]
    }
    txt = arvore.achar(version / f"{pasta.name}.txt") if version else None
    rev = catalogo.revisao_declarada(textos / pasta, textos / txt if txt else None)
    if not rev.data:
        datas = [a.mtime for c, a in arquivos.items() if c.lower().endswith(".pdf") and a.mtime > 0]
        if datas:
            dia = dt.date.fromtimestamp(max(datas)).isoformat()
            rev = catalogo.Revisao(rev.rotulo, dia, aprox=True, tem_pub=rev.tem_pub)
    return Fonte(pasta.name, arquivos, rev, arvore.arquivos[txt] if txt else None)


def _do_legado(arvore: _Arvore, base: PurePosixPath, textos: Path, origem: Origem) -> None:
    presentes: dict[str, list[Fonte]] = {}
    raiz: PurePosixPath | None = None
    for geracao, version in GERACOES.items():
        pasta = arvore.pasta(base, geracao)
        if pasta is None:
            continue
        if raiz is None and arvore.achar(pasta / "manual_type.xml"):
            raiz = pasta
        pasta_version = arvore.pasta(base, version) if version else None
        for manual in arvore.manuais(pasta):
            presentes.setdefault(chave(manual.name), []).append(
                _fonte(arvore, manual, pasta_version, textos)
            )
    for fontes in presentes.values():
        escolhida = fontes[0]
        origem.fontes[escolhida.nome] = escolhida
        mais_nova = max(fontes, key=lambda f: (not f.revisao.aprox, f.revisao.data))
        if not escolhida.revisao.aprox and mais_nova.revisao.data > escolhida.revisao.data:
            origem.avisos.append(
                f"{escolhida.nome}: outra pasta da mídia declara data posterior "
                f"({mais_nova.revisao.data_br}) à da geração usada ({escolhida.revisao.data_br})."
            )
    if raiz is not None:
        _ler_raiz(arvore, raiz, textos, origem)


def _ler_raiz(arvore: _Arvore, base: PurePosixPath, textos: Path, origem: Origem) -> None:
    for nome in ARQUIVOS_DA_RAIZ:
        achado = arvore.achar(base / nome)
        if achado:
            origem.raiz[nome] = arvore.arquivos[achado]
    origem.raiz_xml = catalogo.Raiz.ler(textos / base)


def ler(
    lista: Iterable[tuple[str, int, float]], textos: dict[int, bytes], conhecidos: Iterable[str]
) -> Origem:
    """Lê a pasta escolhida. `textos`: conteúdo dos arquivos de `precisa_do_conteudo`, pela
    posição na lista. `conhecidos`: as pastas de manual do acervo atual."""
    arvore, _ = _montar_arvore(lista)
    por_indice = {a.indice: c for c, a in arvore.arquivos.items()}
    origem = Origem()
    with tempfile.TemporaryDirectory(prefix="saa29-manuais-") as tmp:
        pasta = Path(tmp)
        for indice, conteudo in textos.items():
            caminho = por_indice.get(indice)
            if caminho is not None and precisa_do_conteudo(str(caminho)):
                (pasta / caminho).parent.mkdir(parents=True, exist_ok=True)
                (pasta / caminho).write_bytes(conteudo)
        formato, base, manuais = _localizar(arvore, {chave(n) for n in conhecidos})
        if formato == "legado":
            _do_legado(arvore, base, pasta, origem)
        else:
            version = arvore.pasta(base, catalogo.PASTA_VERSION)
            for manual in manuais:
                origem.fontes[manual.name] = _fonte(arvore, manual, version, pasta)
            _ler_raiz(arvore, base, pasta, origem)
    if not origem.fontes:
        raise OrigemInvalida("Não há manuais nesta pasta.")
    return origem
