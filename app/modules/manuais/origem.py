"""O que a pasta escolhida traz: um CD, um pendrive, uma pasta `data` ou um manual só.

O navegador manda a lista dos arquivos (caminho, tamanho e data) e o conteúdo dos poucos XML e
TXT que dizem a revisão. Isso basta para comparar com o acervo sem enviar nenhum PDF.

Formatos aceitos:

    data      uma pasta com um manual em cada subpasta (o acervo, ou uma cópia dele);
    disco     um DVD da Embraer (Program ou Program_Operational), os dois juntos, ou só a pasta
              Data de um deles. O mesmo manual aparece em mais de uma geração: vale a de revisão
              mais nova, inteira. As outras só servem para completar o que faltou nela
              (completar.py).
"""

from __future__ import annotations

import datetime as dt
import re
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from . import catalogo, completar

PROGRAM, OPERACIONAL = "Program", "Program_Operational"
# A geração mais nova de um DVD vem dentro da pasta Data dele.
DATA_NOVA = "data-alx/data"
# O que só existe na raiz do DVD operacional, e os manuais que só ele traz.
ARQUIVOS_DO_OPERACIONAL = ("dopdata.exe", "dopdata.ini", "installation_operational.pdf")
MANUAIS_DO_OPERACIONAL = {"1bs_alx_0000", "2bi_alx_0000", "5npo_alx_0000"}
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
    # revisões mais antigas do mesmo manual, só com os arquivos que podem completá-lo
    anteriores: list[Fonte] = field(default_factory=list)

    @property
    def bytes(self) -> int:
        proprios = sum(a.bytes for a in self.arquivos.values())
        return proprios + sum(f.bytes for f in self.anteriores)

    def listagem(self) -> dict[str, int]:
        return completar.sem_os_completados({c.lower(): a.bytes for c, a in self.arquivos.items()})


@dataclass
class Origem:
    fontes: dict[str, Fonte] = field(default_factory=dict)
    raiz: dict[str, Arquivo] = field(default_factory=dict)  # XML da raiz, pelo nome
    raiz_xml: catalogo.Raiz = field(default_factory=lambda: catalogo.Raiz({}, {}))
    avisos: list[str] = field(default_factory=list)
    discos: list[str] = field(default_factory=list)  # PROGRAM, OPERACIONAL ou nenhum


@dataclass(frozen=True)
class Disco:
    """Um DVD da Embraer, onde quer que esteja na pasta escolhida."""

    nome: str
    data: PurePosixPath
    version: PurePosixPath | None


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
        # a raiz de um DVD não tem nome: conforme o navegador, o caminho começa por "E:/"
        caminho = re.sub(r"^[A-Za-z]:[/\\]*", "", caminho)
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


def _nome_do_disco(arvore: _Arvore, raiz: PurePosixPath | None, data: PurePosixPath) -> str:
    if raiz is not None and any(arvore.achar(raiz / n) for n in ARQUIVOS_DO_OPERACIONAL):
        return OPERACIONAL
    if raiz is not None and raiz.name.lower() in (PROGRAM.lower(), OPERACIONAL.lower()):
        return OPERACIONAL if raiz.name.lower() == OPERACIONAL.lower() else PROGRAM
    if any(m.name.lower() in MANUAIS_DO_OPERACIONAL for m in arvore.manuais(data)):
        return OPERACIONAL
    return PROGRAM


def _disco(arvore: _Arvore, pasta: PurePosixPath) -> Disco | None:
    """O DVD que tem `pasta` como raiz, ou como a pasta Data."""
    data = arvore.pasta(pasta, "data")
    if data is not None and data in arvore.com_pdf:
        version = arvore.pasta(pasta, catalogo.PASTA_VERSION)
        if (
            version is not None
            or arvore.pasta(data, DATA_NOVA)
            or pasta.name.lower() in (PROGRAM.lower(), OPERACIONAL.lower())
        ):
            return Disco(_nome_do_disco(arvore, pasta, data), data, version)
    if arvore.pasta(pasta, DATA_NOVA) or (
        pasta.name.lower() == "data"
        and any(m.name.lower() in MANUAIS_DO_OPERACIONAL for m in arvore.manuais(pasta))
        and not arvore.achar(pasta / "manual_type.xml")
    ):
        return Disco(_nome_do_disco(arvore, None, pasta), pasta, None)
    return None


def _discos(arvore: _Arvore) -> list[Disco]:
    """O DVD, ou os dois, se estiverem lado a lado; os dois seguem em ordem, Program primeiro."""
    for base in arvore.bases():
        disco = _disco(arvore, base)
        if disco:
            return [disco]
        lado_a_lado = [
            d
            for nome in (PROGRAM, OPERACIONAL)
            if (pasta := arvore.pasta(base, nome.lower())) and (d := _disco(arvore, pasta))
        ]
        if lado_a_lado:
            return lado_a_lado
    return []


def _localizar(
    arvore: _Arvore, conhecidos: set[str]
) -> tuple[PurePosixPath, list[PurePosixPath]]:
    """(pasta base, manuais) de uma pasta que não é um DVD. `conhecidos`: chaves dos manuais
    que o acervo já tem."""
    bases = arvore.bases()
    for base in bases:
        if base.name.lower() == "data" and arvore.manuais(base):
            return base, arvore.manuais(base)
    raiz_xml = ("manual_details.xml", "manual_type.xml")
    for base in bases:
        manuais = arvore.manuais(base)
        if manuais and any(arvore.achar(base / n) for n in raiz_xml):
            return base, manuais
        # Sem os XML da raiz, só entra o que tem marca da Embraer ou já existe no acervo:
        # uma pasta qualquer com PDFs não vira manual.
        manuais = [
            m for m in manuais if m in arvore.com_marca or chave(m.name) in conhecidos
        ]
        if manuais:
            return base, manuais
    raise OrigemInvalida(
        "Não há manuais nesta pasta. Escolha o DVD, a pasta Data dele ou a pasta de um manual."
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


def _dos_discos(arvore: _Arvore, discos: list[Disco], textos: Path, origem: Origem) -> None:
    presentes: dict[str, list[Fonte]] = {}
    raiz: PurePosixPath | None = None
    for disco in discos:
        origem.discos.append(disco.nome)
        for pasta, version in (
            (arvore.pasta(disco.data, DATA_NOVA), None),
            (disco.data, disco.version),
        ):
            if pasta is None:
                continue
            if raiz is None and arvore.achar(pasta / "manual_type.xml"):
                raiz = pasta
            for manual in arvore.manuais(pasta):
                presentes.setdefault(chave(manual.name), []).append(
                    _fonte(arvore, manual, version, textos)
                )
    for fontes in presentes.values():
        # a revisão mais nova; sem data declarada para decidir, a geração mais nova
        escolhida = max(fontes, key=lambda f: "" if f.revisao.aprox else f.revisao.data)
        origem.fontes[escolhida.nome] = escolhida
        _guardar_anteriores(escolhida, [f for f in fontes if f is not escolhida])
    if any(d.version is None for d in discos):
        sem_data = sum(f.revisao.aprox or not f.revisao.data for f in origem.fontes.values())
        if sem_data:
            origem.avisos.append(
                f"A revisão de {sem_data} manuais fica fora da pasta Data. Para comparar também a "
                "data deles, escolha o DVD inteiro."
            )
    if raiz is not None:
        _ler_raiz(arvore, raiz, textos, origem)


def _guardar_anteriores(escolhida: Fonte, outras: list[Fonte]) -> None:
    """Das gerações mais antigas, só o que não há na escolhida: pode ter faltado nela."""
    antigas = [
        f
        for f in outras
        if f.revisao.data and not f.revisao.aprox and f.revisao.data < escolhida.revisao.data
    ]
    nomes = list(escolhida.arquivos)
    for f in sorted(antigas, key=lambda f: f.revisao.data, reverse=True):
        servem = completar.que_faltam(nomes, f.arquivos)
        if servem:
            f.arquivos = {c: f.arquivos[c] for c in servem}
            escolhida.anteriores.append(f)
            nomes += servem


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
        discos = _discos(arvore)
        if discos:
            _dos_discos(arvore, discos, pasta, origem)
        else:
            base, manuais = _localizar(arvore, {chave(n) for n in conhecidos})
            version = arvore.pasta(base, catalogo.PASTA_VERSION)
            for manual in manuais:
                origem.fontes[manual.name] = _fonte(arvore, manual, version, pasta)
            _ler_raiz(arvore, base, pasta, origem)
    if not origem.fontes:
        raise OrigemInvalida("Não há manuais nesta pasta.")
    return origem
