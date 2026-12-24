"""Leitura dos metadados do acervo: títulos, selos, revisões, capítulos e categorias.

RN-02 a RN-07 e RN-11. Tudo aqui lê arquivos pequenos de data/ — os XML e .title ao lado
dos PDFs, ADM_*_PUB.xml, ADM_*_TREE.xml, version/<MANUAL>.txt e os XML da raiz — sem abrir
nenhum PDF (a etapa 1 da varredura não abre PDF, RN-09). Nada é escrito em data/.
"""

from __future__ import annotations

import datetime as dt
import html
import re
from dataclasses import dataclass, replace
from pathlib import Path

from .config import Categoria, Categorias, ler_texto

# version/<PASTA DO MANUAL>.txt fica nesta pasta de data/ (RN-06, nível 2); não é manual.
PASTA_VERSION = "version"
# Ao lado de um PDF que veio da revisão anterior (completar.py): a revisão de onde ele veio.
EXT_ANTERIOR = ".anterior"


# ----------------------------------------------------------------------------- RN-03 / RN-04


def tipo_e_pn(pasta: str) -> tuple[str, str]:
    """RN-03: 'AMM_PART1_1651' → ('AMM_PART1', '1651'); sem sufixo numérico → PN '0000'."""
    m = re.match(r"^(.*)_(\d{4})$", pasta)
    return (m.group(1), m.group(2)) if m else (pasta, "0000")


_ROMANOS = {"1": "I", "2": "II", "3": "III", "4": "IV", "5": "V"}


def sigla(tipo: str) -> str:
    """Nome curto do manual, derivado do tipo: 'AMM_PART1' → 'AMM Parte I'."""
    s = re.sub(r"_PART(\d)$", lambda m: " Parte " + _ROMANOS.get(m.group(1), m.group(1)), tipo)
    return s.replace("_", " ")


@dataclass
class Raiz:
    """XML da raiz de data/: manual_details.xml (RN-03) e manual_type.xml (RN-04)."""

    descricoes: dict[tuple[str, str], str]  # (tipo, pn) → descrição
    catids: dict[str, str]  # tipo → catid

    @classmethod
    def ler(cls, pasta: Path | None) -> Raiz:
        desc: dict[tuple[str, str], str] = {}
        cat: dict[str, str] = {}
        if pasta is None:
            return cls(desc, cat)
        p = pasta / "manual_details.xml"
        if p.is_file():
            for m in re.finditer(
                r'<manual partnumber="([^"]*)" type="([^"]*)">\s*'
                r"<custom-description>([^<]*)</custom-description>",
                _ler(p),
            ):
                desc[(m.group(2), m.group(1))] = html.unescape(m.group(3)).strip()
        p = pasta / "manual_type.xml"
        if p.is_file():
            for m in re.finditer(r'<type typeid="([^"]+)" catid="(\d+)"', _ler(p)):
                cat[m.group(1)] = m.group(2)
        return cls(desc, cat)

    def descricao(self, pasta: str) -> str:
        """RN-03: tipo + PN; senão a do mesmo tipo; senão o nome da pasta."""
        tipo, pn = tipo_e_pn(pasta)
        return (
            self.descricoes.get((tipo, pn))
            or next((v for (t, _pn), v in self.descricoes.items() if t == tipo and v), None)
            or pasta
        )

    def categoria(self, pasta: str, categorias: Categorias) -> Categoria:
        """RN-04: catid de manual_type.xml, salvo remanejamento; tipo desconhecido → Outros."""
        tipo, _ = tipo_e_pn(pasta)
        return categorias.de(tipo, self.catids.get(tipo))


def _ler(caminho: Path) -> str:
    """RN-07, sem nunca interromper: arquivo ilegível vale como vazio."""
    try:
        return ler_texto(caminho)
    except OSError:
        return ""


# ----------------------------------------------------------------------------- RN-06


@dataclass(frozen=True)
class Revisao:
    rotulo: str  # "TSN 17" | "Rev. 10" | ""
    data: str  # AAAA-MM-DD ou ""
    aprox: bool = False  # True = data do PDF mais recente (nível 3)
    tem_pub: bool = False

    @property
    def data_br(self) -> str:
        """Datas sempre em DD/MM/AAAA (RN-06)."""
        return data_br(self.data)


def data_br(iso: str | None) -> str:
    if not iso:
        return ""
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


def _data_mdy(texto: str) -> str:
    """'03/31/2014' (MM/DD/AAAA, como vem em version/*.txt) → '2014-03-31'; inválida → ''."""
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto)
    if not m:
        return ""
    try:
        return dt.date(int(m.group(3)), int(m.group(1)), int(m.group(2))).isoformat()
    except ValueError:
        return ""


def _data_ymd(texto: str) -> str:
    """'20200617' → '2020-06-17'; inválida → ''."""
    try:
        return dt.datetime.strptime(texto, "%Y%m%d").date().isoformat()
    except ValueError:
        return ""


def revisao_declarada(pasta: Path, version_txt: Path | None) -> Revisao:
    """RN-06, níveis 1 e 2: ADM_*_PUB.xml; senão version/<MANUAL>.txt. Sem nenhum → vazia."""
    pub = sorted(pasta.glob("ADM_*PUB.xml"))
    if pub:
        t = _ler(pub[0])
        d = re.search(r'revdate="(\d{8})"', t)
        s = re.search(r'tsn="(\d*)"', t)
        tsn = s.group(1) if s and s.group(1) else "?"
        return Revisao(f"TSN {tsn}", _data_ymd(d.group(1)) if d else "", tem_pub=True)
    if version_txt and version_txt.is_file():
        t = _ler(version_txt)
        r = re.search(r"Rev\.\s*(\S+)", t)
        # O rótulo vem como "Date:" na maioria e "Data:" em parte dos arquivos.
        d = re.search(r"^Dat[ea]:\s*(.*)$", t, re.MULTILINE)
        return Revisao(f"Rev. {r.group(1) if r else '?'}", _data_mdy(d.group(1)) if d else "")
    return Revisao("", "")


def revisao_do_manual(data: Path, pasta: str, mtime_mais_recente: float | None) -> Revisao:
    """RN-06 completa, para um manual de data/: PUB.xml → version/ → data do PDF mais recente."""
    rev = revisao_declarada(data / pasta, data / PASTA_VERSION / f"{pasta}.txt")
    if not rev.data and mtime_mais_recente:
        dia = dt.date.fromtimestamp(mtime_mais_recente).isoformat()
        return Revisao(rev.rotulo, dia, aprox=True, tem_pub=rev.tem_pub)
    return rev


# ----------------------------------------------------------------------------- RN-05


def _byte_legado(c: str) -> bytes:
    """O byte que virou o caractere `c` quando UTF-8 foi lido como cp1252 (ou Latin-1)."""
    try:
        return c.encode("cp1252")
    except UnicodeEncodeError:
        if ord(c) < 256:  # 0x81, 0x8D, 0x8F, 0x90, 0x9D: indefinidos no cp1252
            return bytes([ord(c)])
        raise


def _recodificar(m: re.Match) -> str:
    trecho = m.group(0)
    try:
        return b"".join(_byte_legado(c) for c in trecho).decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return trecho  # E-19: irrecuperável → fica o original


def corrigir_acentuacao(texto: str) -> str:
    """RN-05: desfaz acentuação codificada duas (ou mais) vezes — 'Ã\u0083Â\u008dndice'.

    Cada trecho não-ASCII é reinterpretado como UTF-8; o trecho que não se deixa
    reinterpretar fica como está (E-19). Texto sem sinal de dupla codificação não é tocado.
    """
    for _ in range(4):  # no acervo há nomes codificados até três vezes
        if "Ã" not in texto and "Â" not in texto:
            break
        novo = re.sub(r"[^\x00-\x7f]+", _recodificar, texto)
        if novo == texto:
            break
        texto = novo
    return texto


def nomes_dos_capitulos(pasta_manual: Path) -> dict[str, str]:
    """RN-05: ADM_<MANUAL>_TREE.xml → {label (caminho da pasta no manual): desc corrigido}."""
    tree = sorted(pasta_manual.glob("ADM_*TREE.xml"))
    if not tree:
        return {}
    nomes = {}
    for m in re.finditer(r"<folder\b([^>]*)>", _ler(tree[0])):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        label, desc = attrs.get("label"), attrs.get("desc")
        if label and desc and desc.strip():
            nomes[html.unescape(label)] = corrigir_acentuacao(html.unescape(desc).strip())
    return nomes


def _natural(texto: str) -> tuple:
    """Ordem alfabética natural: 'DOC_2' antes de 'DOC_10', sem diferenciar caixa."""
    return tuple(
        (0, int(p), "") if p.isdigit() else (1, 0, p)
        for p in re.split(r"(\d+)", texto.lower())
        if p
    )


def ordem_da_pasta(nome: str) -> tuple:
    """RN-05: '010_' numérico primeiro; depois CHAPTER_NN pelo número; depois o resto."""
    m = re.match(r"^(\d+)_", nome)
    if m:
        return (0, int(m.group(1)), _natural(nome))
    m = re.match(r"^CHAPTER[_ ]?(\d+)", nome, re.IGNORECASE)
    if m:
        return (1, int(m.group(1)), _natural(nome))
    return (2, 0, _natural(nome))


def ordem_do_documento(nome: str) -> tuple:
    """RN-05: prefixo numérico do nome ('020-', '025-') primeiro; depois ordem natural."""
    m = re.match(r"^(\d+)-", nome)
    if m:
        return (0, int(m.group(1)), _natural(nome))
    return (1, 0, _natural(nome))


# ----------------------------------------------------------------------------- RN-02 / RN-11


@dataclass(frozen=True)
class Auxiliar:
    """O que o arquivo auxiliar (.xml ou .title) diz de um PDF."""

    titulo: str | None = None
    revisao: str | None = None  # N | R | U | None
    rev_temporaria: bool = False
    md5_declarado: str | None = None


# Só o cabeçalho interessa: o <data> que vem depois traz o texto do documento inteiro.
_LIMITE_CABECALHO = 64 * 1024


def _auxiliar_xml(caminho: Path) -> Auxiliar:
    with open(caminho, "rb") as arq:
        bruto = arq.read(_LIMITE_CABECALHO)
    corte = bruto.find(b"<data")
    if corte >= 0:
        bruto = bruto[:corte]
    try:
        t = bruto.decode("utf-8")
    except UnicodeDecodeError:
        t = bruto.decode("cp1252", "replace")  # RN-07
    # Expressões regulares, não um parser: 12 auxiliares do acervo são XML malformado e
    # ainda assim têm título e hash legíveis.
    titulo = re.search(r"<title>(.*?)</title>", t, re.DOTALL)
    chg = re.search(r'\bchg="([^"]*)"', t)
    tr = re.search(r'\bis_tr="([^"]*)"', t)
    hash_ = re.search(r"<hash>\s*([0-9A-Fa-f]{32})\s*</hash>", t)
    return Auxiliar(
        titulo=_limpo(html.unescape(titulo.group(1))) if titulo else None,
        revisao=chg.group(1).strip().upper() if chg else None,
        rev_temporaria=bool(tr and tr.group(1).strip().lower() == "true"),
        md5_declarado=hash_.group(1).lower() if hash_ else None,
    )


def _auxiliar_title(caminho: Path, nome_pdf: str) -> Auxiliar:
    linhas = _ler(caminho).splitlines()
    titulo = None
    if len(linhas) > 1:
        titulo = linhas[1].strip()
        if titulo.lower().startswith(nome_pdf.lower()):  # "NOME.PDF título"
            titulo = titulo[len(nome_pdf) :].strip()
    selo = linhas[2].strip().upper() if len(linhas) > 2 else ""
    # RN-11: REVISED → Revisado; NEW (6 casos no acervo) → Novo.
    revisao = {"REVISED": "R", "NEW": "N"}.get(selo, "U" if selo else None)
    return Auxiliar(titulo=_limpo(titulo), revisao=revisao)


def _limpo(texto: str | None) -> str | None:
    if texto is None:
        return None
    texto = " ".join(texto.split())
    return texto or None


def ler_auxiliar(pdf: Path) -> Auxiliar:
    """Arquivo auxiliar de mesmo nome: .xml (gerações ALX e PROG) ou .title (OPER).

    Ausente, ilegível ou malformado → Auxiliar vazio (E-03): título pelo nome do arquivo e
    sem selo. Nunca levanta exceção.

    Os selos dizem o que mudou na revisão do próprio documento: num documento completado com
    a revisão anterior, não dizem nada sobre a que está em uso.
    """
    aux = _auxiliar(pdf)
    return replace(aux, revisao=None, rev_temporaria=False) if revisao_anterior(pdf) else aux


def revisao_anterior(pdf: Path) -> str:
    """'Rev. 10, 25/04/2016' num documento completado com a revisão anterior; senão, ''."""
    marca = pdf.with_suffix(EXT_ANTERIOR)
    return " ".join(_ler(marca).split())[:80] if marca.is_file() else ""


def _auxiliar(pdf: Path) -> Auxiliar:
    for ext in (".xml", ".XML"):
        aux = pdf.with_suffix(ext)
        if aux.is_file():
            try:
                return _auxiliar_xml(aux)
            except OSError:
                break
    for ext in (".title", ".TITLE"):
        aux = pdf.with_suffix(ext)
        if aux.is_file():
            return _auxiliar_title(aux, pdf.name)
    return Auxiliar()


def titulo_pelo_nome(nome_arquivo: str) -> str:
    """RN-02, nível 4: nome do arquivo sem extensão, com '_' trocado por espaço."""
    return re.sub(r"\.pdf$", "", nome_arquivo, flags=re.IGNORECASE).replace("_", " ").strip()


_TITULOS_GENERICOS = re.compile(
    r"^(untitled|sem t[ií]tulo|document\d*|microsoft word.*|.*\.(pdf|doc|docx|indd|fm|sgm|xml))$",
    re.IGNORECASE,
)


def titulo_dos_metadados(titulo_interno: str | None) -> str | None:
    """RN-02, nível 3: título dos metadados internos do PDF, se não for genérico.

    Os metadados só são lidos quando o PDF é aberto (etapa 2, RN-09); a etapa 1 usa os
    níveis 1, 2 e 4. No acervo atual todo PDF tem arquivo auxiliar com título.
    """
    t = _limpo(titulo_interno)
    if not t or len(t) < 3 or _TITULOS_GENERICOS.match(t):
        return None
    return t


def titulo(pdf: Path, aux: Auxiliar) -> str:
    """RN-02, níveis 1, 2 e 4."""
    return aux.titulo or titulo_pelo_nome(pdf.name)


SELOS = {"N": "Novo", "R": "Revisado"}


def selos(revisao: str | None, rev_temporaria: bool) -> list[str]:
    """RN-11: N → Novo; R → Revisado; U e qualquer outro → nada; is_tr → Rev. temporária."""
    s = [SELOS[revisao]] if revisao in SELOS else []
    if rev_temporaria:
        s.append("Rev. temporária")
    return s


# ----------------------------------------------------------------------------- RN-10


_CODIGO = re.compile(r"(?<!\d)\d{2}-\d{2}(?:-\d{2})*(?!\d)")


def codigo(nome_arquivo: str, titulo_doc: str | None = None) -> str | None:
    """Código ATA do documento ('75-30-00'), do nome do arquivo ou, senão, do título."""
    for fonte in (nome_arquivo, titulo_doc or ""):
        m = _CODIGO.search(fonte)
        if m:
            return m.group(0)
    return None
