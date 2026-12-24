"""Códigos de falha do FIM → manual de manutenção (pedido do Bruno em 17/11/2026).

O FIM (Manual de Pesquisa de Panes) traz, em cada capítulo, quatro índices em tabela:

    655-…-MAINLIST   código (MM) · mensagem de manutenção · procedimento    "ADC 001"
    660-…-FAULTCODE  código de falha · mensagem CAS · código (MM) · procedimento
    610-…-CASLIST    mensagem CAS · tipo · descrição · código de falha
    620-…-OBSLIST    descrição da falha observada · código de falha

O procedimento (ex.: 34-15-00-810-801-A) é um PDF do próprio FIM
(FIM1741_34-15-00-810-801-A-.PDF). Ele manda o mecânico ao AMM, ao WM e ao AIPC — no texto,
"(AMM MPP 34-15-01/401)", e num link para o documento. Este módulo lê os índices, liga cada
falha ao seu procedimento e cada procedimento às referências de manutenção, e grava tudo em
`codigos-de-falha.json`, na pasta do índice.

O JSON é derivado do acervo (conteúdo restrito, R-1): nunca vai para
o Git, e é refeito por `python -m scripts.manuais.varrer` sempre que o FIM mudar.
"""

from __future__ import annotations

import bisect
import datetime as dt
import json
import logging
import multiprocessing
import re
import threading
import unicodedata
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

from . import catalogo, extracao, leitura_pdf, links
from .config import PREFIXO

log = logging.getLogger(__name__)

ARQUIVO = "codigos-de-falha.json"
FORMATO = "manuais-a29/codigos-de-falha"
# 2: AMM indireto pela cadeia de procedimentos do FIM ("indiretas", "via")
# 3: a mensagem CAS vale para todas as linhas que a célula dela cobre
VERSAO = 3

# índice do FIM → tipo da entrada no JSON
LISTAS = {
    "MAINLIST": "manutencao",
    "FAULTCODE": "codigo",
    "CASLIST": "cas",
    "OBSLIST": "observada",
}
_NOME_DA_LISTA = re.compile(r"-(MAINLIST|FAULTCODE|CASLIST|OBSLIST)\.PDF$", re.IGNORECASE)

# procedimento de isolamento: 34-15-00-810-801-A (a letra final às vezes falta)
_PROCEDIMENTO = re.compile(r"\d{2}-\d{2}-\d{2}-\d{3}-\d{3}(?:-[A-Z])?")
_CODIGO = re.compile(r"\d{6,10}")

# "(AMM MPP 34-15-01/401 e AIPC 34-15-00)", "(WM 34-15-50)", "(AMM SDS 42-20-00/1)"
_REFERENCIA = re.compile(
    r"\b(AMM\s+MPP|AMM\s+SDS|AMM|WM|AIPC|SRM|CMM|SSM|FIM)\s+"
    r"(\d{2}-\d{2}-\d{2}(?:-\d{2}(?!\d))?(?:-\d{3}-\d{3}(?:-[A-Z])?)?)(?:/(\d+))?"
)
# referência → início do nome da pasta do manual em data/ (para casar com o link)
_PASTA_DA_REFERENCIA = {
    "AMM MPP": ("AMM_PART2",),
    "AMM SDS": ("AMM_PART1",),
    "AMM": ("AMM_PART1", "AMM_PART2"),
    "WM": ("WM_",),
    "AIPC": ("AIPC_",),
    "SRM": ("SRM_",),
    "CMM": ("CMM_",),
    "SSM": ("SSM_",),
    "FIM": ("FIM_",),
}
# papel de cada manual de destino, para quem lê o JSON
_PAPEL = {
    "AMM MPP": "tarefa de manutenção",
    "AMM SDS": "descrição do sistema",
    "AMM": "manutenção",
    "WM": "diagrama elétrico",
    "AIPC": "catálogo de peças",
    "SRM": "reparo estrutural",
    "CMM": "manutenção de componente",
    "SSM": "esquemático do sistema",
    "FIM": "outro procedimento de pesquisa de panes",
}


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def _coluna(cabecalho: str) -> str | None:
    """Nome da coluna pelo texto do cabeçalho, como cada capítulo o escreve."""
    h = re.sub(r"[^A-Z]", "", _sem_acento(cabecalho).upper())
    if h.startswith("CODIGODEFALHAMM"):
        return "codigo_mm"
    if h.startswith("CODIGODEFALHA"):
        return "codigo"
    if h.startswith("MENSAGEMCAS"):
        return "cas"
    if h.startswith("MENSAGEMDEMANUTENCAO"):
        return "mensagem"
    if h.startswith("PROCEDIMENTO"):
        return "procedimento"
    if h.startswith("TIPO"):
        return "nivel"
    if h.startswith("DESCRIC"):  # "DESCRIÇÃO", "DESCRIÇÃ0 DA FALHA"
        return "descricao"
    return None


_NIVEL_ENTRE_PARENTESES = re.compile(r"^(.*?)\s*\((CAUTION|WARNING|ADVISORY|STATUS)\)$", re.I)


def _mensagem_cas(mensagem: str | None, nivel: str | None) -> tuple[str | None, str | None]:
    """A mensagem CAS sem o nível colado: "STORM C" (índice do capítulo, a inicial do tipo
    vem na célula) e "STORM (CAUTION)" (índice de códigos) → ("STORM", "CAUTION")."""
    if not mensagem:
        return mensagem, nivel
    m = _NIVEL_ENTRE_PARENTESES.match(mensagem)
    if m:
        return m.group(1), nivel or m.group(2).upper()
    if nivel and re.search(rf"\s{re.escape(nivel[0])}$", mensagem, re.I):
        return mensagem[:-2].rstrip(), nivel
    return mensagem, nivel


def _procedimentos(texto: str) -> list[str]:
    """ "34 - 15 - 00 - 810 - 801 - A" ou "34-15-00-810-801-A" → ["34-15-00-810-801-A"]."""
    compacto = re.sub(r"\s*-\s*", "-", texto)
    return list(dict.fromkeys(_PROCEDIMENTO.findall(compacto)))


@dataclass
class Linha:
    """Uma linha de um dos quatro índices."""

    lista: str  # MAINLIST | FAULTCODE | CASLIST | OBSLIST
    capitulo: str
    documento: str  # o índice, relativo a data/
    pagina: int
    campos: dict[str, str] = field(default_factory=dict)


def ler_lista(pdf: Path, rel: str) -> list[Linha]:
    """As linhas de um índice do FIM, coluna a coluna pelo cabeçalho."""
    lista = _NOME_DA_LISTA.search(pdf.name).group(1).upper()
    m = re.search(r"CHAPTER[_ ]?(\d+)", rel, re.IGNORECASE)
    capitulo = m.group(1) if m else ""
    linhas: list[Linha] = []
    colunas: list[str | None] | None = None  # as da tabela anterior, para a que continua
    acima: dict[str, str] = {}  # código e mensagem CAS da última linha que os traz
    for n, tabela in leitura_pdf.tabelas(pdf):
        for celulas in tabela:
            nomes = [_coluna(c) for c in celulas]
            if sum(1 for x in nomes if x) >= 2:  # cabeçalho (repetido a cada página)
                colunas = nomes
                continue
            if colunas is None or len(colunas) != len(celulas) or not any(celulas):
                continue
            campos = {c: v for c, v in zip(colunas, celulas, strict=True) if c and v}
            if lista == "FAULTCODE" and campos:
                # AVIONICS cobre centenas de linhas numa célula mesclada, que só vem escrita
                # na primeira linha de cada página: as outras são da mesma mensagem
                if "codigo" in campos or "cas" in campos:
                    acima = {k: campos[k] for k in ("codigo", "cas") if k in campos}
                else:
                    campos = {**acima, **campos}
            if campos:
                linhas.append(Linha(lista, capitulo, rel, n, campos))
    return linhas


@dataclass
class Referencia:
    manual: str  # "AMM MPP", "WM", "AIPC"…
    ref: str  # "34-15-01/401"
    documento: str | None = None  # relativo a data/
    titulo: str | None = None
    pasta: str | None = None  # CMM: a pasta do manual do componente (MANUAL/CMM_1702)

    def como_dict(self) -> dict:
        d = {
            "manual": self.manual,
            "ref": self.ref,
            "papel": _PAPEL.get(self.manual, ""),
            "documento": self.documento,
            "titulo": self.titulo,
        }
        if self.pasta:
            d["pasta"] = self.pasta
        return d


def _titulo(data: Path, caminho: str | None) -> str | None:
    if not caminho:
        return None
    pdf = data / caminho
    try:
        return catalogo.titulo(pdf, catalogo.ler_auxiliar(pdf))
    except Exception:  # auxiliar ilegível: o nome do arquivo serve
        return catalogo.titulo_pelo_nome(pdf.name)


class Acervo:
    """Os PDFs de data/ por pasta de manual, para achar o documento de uma referência que o
    procedimento cita sem link ("CMM 24-34-10", "AMM 35-10-00-720-801")."""

    def __init__(self, data: Path):
        self.por_pasta: dict[str, list[str]] = {}
        # CMM: um manual por componente, numa pasta cujo nome por extenso traz o ATA —
        # "CMM-1702 (24-31-06) - Painel Eletrical" (ADM_*_TREE.xml)
        self.cmm: dict[str, tuple[str, str]] = {}  # ATA → (MANUAL/PASTA, nome por extenso)
        for pasta in sorted(p for p in data.iterdir() if p.is_dir()):
            self.por_pasta[pasta.name.upper()] = sorted(
                x.relative_to(data).as_posix() for x in pasta.rglob("*.[Pp][Dd][Ff]")
            )
            if pasta.name.upper().startswith("CMM_"):
                for sub, nome in catalogo.nomes_dos_capitulos(pasta).items():
                    for ata in re.findall(r"\((\d{2}-\d{2}-\d{2})\)", nome):
                        self.cmm.setdefault(ata, (f"{pasta.name}/{sub}", nome))

    def achar(self, manual: str, codigo: str) -> str | None:
        """O documento do manual cujo nome traz o código — inteiro, senão os três primeiros
        grupos (capítulo-seção-assunto, onde fica a tarefa). AMM sem parte: a II (tarefas)."""
        prefixos = _PASTA_DA_REFERENCIA.get(manual, ())
        if manual == "AMM":
            prefixos = ("AMM_PART2", "AMM_PART1")
        grupos = codigo.split("-")
        tentativas = [codigo] + (["-".join(grupos[:3])] if len(grupos) > 3 else [])
        for alvo in tentativas:
            for prefixo in prefixos:
                for pasta, arquivos in self.por_pasta.items():
                    if not pasta.startswith(prefixo):
                        continue
                    padrao = re.compile(r"(?<![\d-])" + re.escape(alvo) + r"(?![\d])")
                    achados = [a for a in arquivos if padrao.search(a.rsplit("/", 1)[-1])]
                    if achados:
                        return min(achados, key=len)  # o mais direto: X_24-34-10.PDF
        return None


def ler_procedimento(
    data: Path, rel: str, acervo: Acervo | None = None
) -> tuple[str | None, list[Referencia]]:
    """Título e referências de manutenção de um procedimento do FIM.

    Cada referência do texto ("AMM MPP 34-15-01/401") é casada com o link do próprio PDF
    que leva a um documento daquele manual com aquele código; sem link, pelo nome do
    arquivo no manual certo. Os links que o texto não nomeia entram também, com o manual
    tirado da pasta de destino.
    """
    ext = extracao.extrair(data / rel)
    if ext.erro:
        log.warning("procedimento ilegível: %s (%s)", rel, ext.erro)
        return None, []
    destinos: list[str] = []
    for lk in ext.links:
        arquivo, _ = links.resolver_link(data, rel, lk.arquivo)
        if arquivo.caminho and arquivo.caminho != rel and arquivo.caminho not in destinos:
            destinos.append(arquivo.caminho)
    texto = " ".join(ext.textos)
    refs: list[Referencia] = []
    vistos: set[tuple[str, str]] = set()
    usados: set[str] = set()
    for m in _REFERENCIA.finditer(texto):
        manual = re.sub(r"\s+", " ", m.group(1))
        codigo = m.group(2)
        ref = codigo + (f"/{m.group(3)}" if m.group(3) else "")
        if manual == "FIM" and codigo in rel:  # o próprio procedimento, no cabeçalho
            continue
        if (manual, ref) in vistos:
            continue
        vistos.add((manual, ref))
        pastas = _PASTA_DA_REFERENCIA.get(manual, ())
        codigo3 = "-".join(codigo.split("-")[:3])
        doc = next(
            (
                d
                for d in destinos
                if d.upper().startswith(pastas)
                and (codigo in d.rsplit("/", 1)[-1] or codigo3 in d.rsplit("/", 1)[-1])
            ),
            None,
        )
        if doc is None and acervo is not None:
            doc = acervo.achar(manual, codigo)
        if doc:
            usados.add(doc)
        cmm = acervo.cmm.get(codigo) if (acervo and manual == "CMM" and not doc) else None
        if cmm:
            refs.append(Referencia(manual, ref, None, cmm[1], cmm[0]))
            continue
        refs.append(Referencia(manual, ref, doc, _titulo(data, doc)))
    for d in destinos:  # links sem referência no texto
        if d in usados:
            continue
        pasta = d.split("/", 1)[0].upper()
        manual = next(
            (
                k
                for k, prefixos in _PASTA_DA_REFERENCIA.items()
                if k not in ("AMM",) and pasta.startswith(prefixos)
            ),
            pasta,
        )
        cod = catalogo.codigo(d.rsplit("/", 1)[-1]) or ""
        refs.append(Referencia(manual, cod, d, _titulo(data, d)))
    titulo = _titulo(data, rel)
    return titulo, refs


MAX_NIVEIS_FIM = 2  # quantos procedimentos do FIM seguir até achar o AMM


def _sem_amm(refs: list[dict]) -> bool:
    return not any(r["manual"].startswith("AMM") for r in refs)


def _codigo_do_procedimento(ref: dict) -> str | None:
    """ "28-44-00-810-801-A" de uma referência ao FIM (pelo texto ou pelo nome do arquivo)."""
    for texto in (ref.get("ref") or "", (ref.get("documento") or "").rsplit("/", 1)[-1]):
        achados = _procedimentos(texto)
        if achados:
            return achados[0]
    return None


def _amm_indireto(proc: str, referencias_de) -> list[dict]:
    """O AMM que os procedimentos do FIM citados por `proc` indicam, em largura, até
    MAX_NIVEIS_FIM níveis; para no primeiro nível que achar algum. Cada referência leva em
    "via" a cadeia de procedimentos percorrida."""
    vistos = {proc}
    nivel = [(proc, [])]
    for _ in range(MAX_NIVEIS_FIM):
        achadas: list[dict] = []
        proximo: list[tuple[str, list[str]]] = []
        for origem, cadeia in nivel:
            for r in referencias_de(origem):
                if r["manual"] != "FIM":
                    continue
                destino = _codigo_do_procedimento(r)
                if not destino or destino in vistos:
                    continue
                vistos.add(destino)
                via = cadeia + [destino]
                for x in referencias_de(destino):
                    if x["manual"].startswith("AMM"):
                        nova = {**x, "via": via}
                        if all((a["manual"], a["ref"]) != (x["manual"], x["ref"]) for a in achadas):
                            achadas.append(nova)
                proximo.append((destino, via))
        if achadas:
            return achadas
        nivel = proximo
    return []


def _manuais_fim(data: Path) -> list[str]:
    return sorted(
        p.name for p in data.iterdir() if p.is_dir() and p.name.upper().startswith("FIM_")
    )


def gerar(data: Path) -> dict:
    """Lê os índices e os procedimentos de todo FIM em data/ → o conteúdo do JSON."""
    data = Path(data).resolve()
    falhas: list[dict] = []
    procedimentos: dict[str, dict] = {}
    fontes: list[dict] = []
    arquivo_de_todo_proc: dict[str, str] = {}  # de todos os FIM, para seguir a cadeia
    for pasta in _manuais_fim(data):
        raiz = data / pasta
        mais_recente = max((p.stat().st_mtime for p in raiz.rglob("*.[Pp][Dd][Ff]")), default=None)
        rev = catalogo.revisao_do_manual(data, pasta, mais_recente)
        fontes.append({"manual": pasta, "revisao": rev.rotulo, "data": rev.data})

        # procedimento → PDF do FIM, pelo nome do arquivo
        arquivo_do_proc: dict[str, str] = {}
        for pdf in raiz.rglob("*.[Pp][Dd][Ff]"):
            for proc in _procedimentos(pdf.stem):
                arquivo_do_proc.setdefault(proc, pdf.relative_to(data).as_posix())
        for proc, rel in arquivo_do_proc.items():
            arquivo_de_todo_proc.setdefault(proc, rel)

        linhas: list[Linha] = []
        for pdf in sorted(raiz.rglob("*.[Pp][Dd][Ff]")):
            if _NOME_DA_LISTA.search(pdf.name):
                linhas += ler_lista(pdf, pdf.relative_to(data).as_posix())

        # código de falha → procedimentos (FAULTCODE e MAINLIST), para as CAS e observadas
        do_codigo: dict[str, list[str]] = {}
        for ln in linhas:
            procs = _procedimentos(ln.campos.get("procedimento", ""))
            for chave in ("codigo", "codigo_mm"):
                for cod in _CODIGO.findall(ln.campos.get(chave, "")):
                    lista = do_codigo.setdefault(cod, [])
                    lista += [p for p in procs if p not in lista]

        vistas: dict[tuple, dict] = {}
        com_varios_mm: list[dict] = []
        for ln in linhas:
            c = ln.campos
            codigos = _CODIGO.findall(c.get("codigo", "")) + _CODIGO.findall(c.get("codigo_mm", ""))
            procs = _procedimentos(c.get("procedimento", ""))
            if not procs:
                for cod in codigos:
                    procs += [p for p in do_codigo.get(cod, []) if p not in procs]
            entrada = {
                "tipo": LISTAS[ln.lista],
                "mensagem": c.get("mensagem") or c.get("cas") or None,
                "nivel": c.get("nivel"),
                "descricao": c.get("descricao"),
                "codigo": _CODIGO.findall(c.get("codigo", ""))[:1][0]
                if _CODIGO.findall(c.get("codigo", ""))
                else None,
                "codigo_mm": _CODIGO.findall(c.get("codigo_mm", ""))[:1][0]
                if _CODIGO.findall(c.get("codigo_mm", ""))
                else None,
                "capitulo": ln.capitulo,
                "procedimentos": procs,
                "indice": {"documento": ln.documento, "pagina": ln.pagina},
            }
            if ln.lista in ("CASLIST", "FAULTCODE"):
                entrada["mensagem"], entrada["nivel"] = _mensagem_cas(
                    entrada["mensagem"], entrada["nivel"]
                )
            if ln.lista == "MAINLIST" and entrada["codigo"] is None:
                entrada["codigo"], entrada["codigo_mm"] = entrada["codigo_mm"], None
            # a mesma falha aparece no índice do capítulo e no geral (FRSEC), às vezes sem
            # o código numérico: uma entrada só, com tudo o que as duas dizem
            chave = (
                entrada["tipo"],
                entrada["mensagem"] or "",
                entrada["descricao"] or "" if entrada["tipo"] == "observada" else "",
                entrada["codigo"] or "" if entrada["tipo"] in ("codigo", "observada") else "",
            )
            ja = vistas.get(chave)
            if ja is None:
                entrada["indices"] = [entrada.pop("indice")]
                vistas[chave] = entrada
                falhas.append(entrada)
            else:
                if ja["codigo_mm"] and entrada["codigo_mm"] not in (None, ja["codigo_mm"]):
                    com_varios_mm.append(ja)
                for k in ("nivel", "descricao", "codigo", "codigo_mm"):
                    ja[k] = ja[k] or entrada[k]
                if ln.capitulo and not ja["capitulo"]:
                    ja["capitulo"] = ln.capitulo
                ja["procedimentos"] += [p for p in procs if p not in ja["procedimentos"]]
                if entrada["indice"] not in ja["indices"]:
                    ja["indices"].append(entrada["indice"])
            for p in procs:
                procedimentos.setdefault(p, {"documento": arquivo_do_proc.get(p)})
        for entrada in com_varios_mm:  # nenhum deles é "o" código (MM) da mensagem
            entrada["codigo_mm"] = None

    acervo = Acervo(data)
    for _proc, info in sorted(procedimentos.items()):
        if info["documento"] is None:
            info.update(titulo=None, referencias=[])
            continue
        titulo, refs = ler_procedimento(data, info["documento"], acervo)
        info["titulo"] = titulo
        info["referencias"] = [r.como_dict() for r in refs]

    # procedimento que não cita o AMM mas manda para outro do FIM: o AMM do destino,
    # marcado como indireto, com a cadeia percorrida em "via"
    lidos: dict[str, list[dict]] = {p: i["referencias"] for p, i in procedimentos.items()}

    def referencias_de(proc: str) -> list[dict]:
        if proc not in lidos:
            rel = arquivo_de_todo_proc.get(proc)
            lidos[proc] = (
                [r.como_dict() for r in ler_procedimento(data, rel, acervo)[1]] if rel else []
            )
        return lidos[proc]

    for proc, info in procedimentos.items():
        if not _sem_amm(info["referencias"]):
            continue
        indiretas = _amm_indireto(proc, referencias_de)
        if indiretas:
            info["indiretas"] = indiretas

    falhas = [{k: v for k, v in f.items() if v not in (None, "")} for f in falhas]
    # o "manual de manutenção adequado" de cada falha, já resolvido: as referências ao AMM
    # (as diretas; sem nenhuma, as indiretas)
    for f in falhas:
        amm: list[dict] = []
        for chave in ("referencias", "indiretas"):
            for p in f["procedimentos"]:
                for r in procedimentos.get(p, {}).get(chave, []):
                    if r["manual"].startswith("AMM") and r not in amm:
                        amm.append(r)
            if amm:
                break
        f["manutencao"] = amm

    resumo = {
        "falhas": len(falhas),
        "por_tipo": {t: sum(1 for f in falhas if f["tipo"] == t) for t in LISTAS.values()},
        "procedimentos": len(procedimentos),
        "procedimentos_sem_pdf": sorted(p for p, i in procedimentos.items() if not i["documento"]),
        "falhas_sem_procedimento": sum(1 for f in falhas if not f["procedimentos"]),
        "falhas_sem_amm": sum(1 for f in falhas if f["procedimentos"] and not f["manutencao"]),
        "falhas_com_amm_indireto": sum(
            1 for f in falhas if f["manutencao"] and all("via" in r for r in f["manutencao"])
        ),
        "referencias_sem_documento": sorted(
            {
                f"{r['manual']} {r['ref']}"
                for i in procedimentos.values()
                for r in i["referencias"]
                if not r["documento"] and not r.get("pasta")
            }
        ),
    }
    return {
        "formato": FORMATO,
        "versao": VERSAO,
        "gerado_em": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "assinatura": assinatura(data),
        "fontes": fontes,
        "resumo": resumo,
        "falhas": falhas,
        "procedimentos": procedimentos,
    }


def gravar(data: Path, index: Path) -> tuple[Path, dict]:
    """Gera e grava index/codigos-de-falha.json (de forma atômica) → (arquivo, conteúdo)."""
    conteudo = gerar(data)
    index = Path(index)
    index.mkdir(parents=True, exist_ok=True)
    destino = index / ARQUIVO
    temporario = destino.with_suffix(".tmp")
    temporario.write_text(json.dumps(conteudo, ensure_ascii=False, indent=1), encoding="utf-8")
    temporario.replace(destino)
    return destino, conteudo


# ----------------------------------------------------------------------------- atualização


def assinatura(data: Path) -> dict[str, list]:
    """O que identifica o FIM em data/: por pasta, [nº de PDFs, bytes, mtime mais recente].
    Mudou (FIM novo, revisão nova, pasta trocada pela atualização por mídia) → refazer."""
    resultado: dict[str, list] = {}
    for pasta in _manuais_fim(Path(data)):
        pdfs = [p.stat() for p in (Path(data) / pasta).rglob("*.[Pp][Dd][Ff]")]
        resultado[pasta] = [
            len(pdfs),
            sum(x.st_size for x in pdfs),
            int(max((x.st_mtime for x in pdfs), default=0)),
        ]
    return resultado


_gerando = threading.Lock()


def precisa_gerar(data: Path, index: Path) -> bool:
    """Há FIM em data/ e o JSON falta, é de outro formato ou de outro FIM."""
    atual = assinatura(data)
    if not atual:
        return False
    try:
        guardado = json.loads((Path(index) / ARQUIVO).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return (
        guardado.get("formato") != FORMATO
        or guardado.get("versao") != VERSAO
        or guardado.get("assinatura") != atual
    )


def atualizar_se_preciso(data: Path, index: Path) -> bool:
    """Refaz o JSON quando o FIM mudou. Um por vez; True se refez. Nunca levanta."""
    if not _gerando.acquire(blocking=False):
        return False
    try:
        if not precisa_gerar(data, index):
            return False
        log.info("códigos de falha: gerando o índice a partir do FIM")
        arquivo, conteudo = gravar(data, index)
        log.info("códigos de falha: %d falhas em %s", conteudo["resumo"]["falhas"], arquivo)
        return True
    except Exception:
        log.exception("falha ao gerar o índice de códigos de falha")
        return False
    finally:
        _gerando.release()


def _gerar_no_filho(data: str, index: str) -> None:
    gravar(Path(data), Path(index))


def atualizar_em_processo(data: Path, index: Path) -> bool:
    """Como atualizar_se_preciso, mas a leitura do FIM roda num processo à parte ("spawn",
    como a etapa 2 da varredura): a detecção de tabelas em centenas de PDFs passa de 200 MB,
    e isso não pode pesar no processo do programa (NF-01). Espera o filho terminar."""
    if not _gerando.acquire(blocking=False):
        return False
    try:
        if not precisa_gerar(data, index):
            return False
        log.info("códigos de falha: gerando o índice a partir do FIM (processo à parte)")
        filho = multiprocessing.get_context("spawn").Process(
            target=_gerar_no_filho, args=(str(data), str(index)), name="falhas", daemon=True
        )
        filho.start()
        filho.join()
        if filho.exitcode != 0:
            log.error("códigos de falha: a geração terminou com código %s", filho.exitcode)
            return False
        log.info("códigos de falha: índice gravado em %s", Path(index) / ARQUIVO)
        return True
    except Exception:
        log.exception("falha ao gerar o índice de códigos de falha")
        return False
    finally:
        _gerando.release()


def gerando() -> bool:
    return _gerando.locked()


# ----------------------------------------------------------------------------- consulta

# referência → ordem de exibição: o AMM primeiro (é o manual de manutenção), depois o resto
_ORDEM_DO_MANUAL = ["AMM MPP", "AMM", "AMM SDS", "WM", "AIPC", "CMM", "SRM", "SSM", "FIM"]
MAX_SUGESTOES = 30


def chaves(texto: str) -> set[str]:
    """Formas de escrever uma mensagem ou código que devem casar.

    "ADC 001", "adc001", "ADC 1", "adc_001" → ADC001 e ADC1; "MDP1 038" → MDP1038 e MDP138;
    "34-15-00-810-801-A" → 341500810801A. Sem acento, maiúsculas, só letras e dígitos.
    """
    t = _sem_acento(texto).upper().strip()
    compacto = re.sub(r"[^A-Z0-9]", "", t)
    if not compacto:
        return set()
    resultado = {compacto}
    m = re.fullmatch(r"(.*?[A-Z0-9/_])[\s_]+0*(\d+)", t)  # número separado: tira os zeros
    if m:
        resultado.add(re.sub(r"[^A-Z0-9]", "", m.group(1)) + m.group(2))
    m = re.fullmatch(r"([A-Z][A-Z/_]*)0*(\d+)", compacto)  # "ADC001" digitado junto
    if m:
        resultado.add(m.group(1) + m.group(2))
    return resultado


def _url_doc(caminho: str) -> str:
    return f"{PREFIXO}/doc/" + urllib.parse.quote(caminho, safe="/")


@dataclass
class Achado:
    """Uma falha encontrada, pronta para a tela: com os procedimentos e as referências."""

    falha: dict
    procedimentos: list[dict]


def _assunto(titulo: str | None, codigo: str) -> str:
    """ "FIM-1741 - 21-26-00-810-801-A - FALHA NO ADC." → "FALHA NO ADC"."""
    return (titulo or "").rsplit(codigo, 1)[-1].strip(" -.")


class IndiceDeFalhas:
    """O JSON carregado, com as chaves de procura."""

    def __init__(self, conteudo: dict):
        self.conteudo = conteudo
        self.falhas: list[dict] = conteudo.get("falhas", [])
        self.procedimentos: dict[str, dict] = conteudo.get("procedimentos", {})
        self._por_chave: dict[str, list[int]] = {}
        self._mensagens: list[tuple[str, str]] = []  # (chave compacta, mensagem) p/ sugestões
        for i, f in enumerate(self.falhas):
            nomes = [f.get("mensagem"), f.get("codigo"), f.get("codigo_mm")]
            if f.get("tipo") == "observada":
                nomes.append(f.get("descricao"))
            for nome in nomes:
                for k in chaves(nome or ""):
                    self._por_chave.setdefault(k, []).append(i)
            if f.get("mensagem"):
                self._mensagens.append(
                    (re.sub(r"[^A-Z0-9]", "", f["mensagem"].upper()), f["mensagem"])
                )
        # procedimento → mensagens de manutenção que o indicam: "ADC 001", "ADC 002"
        self._mensagens_do: dict[str, list[str]] = {}
        for f in self.falhas:
            if f.get("tipo") == "manutencao" and f.get("mensagem"):
                for p in f.get("procedimentos", []):
                    nomes = self._mensagens_do.setdefault(p, [])
                    if f["mensagem"] not in nomes:
                        nomes.append(f["mensagem"])
        self._por_procedimento = {re.sub(r"[^A-Z0-9]", "", p): p for p in self.procedimentos}
        self._mensagens.sort()

    @classmethod
    def carregar(cls, index: Path) -> IndiceDeFalhas | None:
        try:
            conteudo = json.loads((Path(index) / ARQUIVO).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if conteudo.get("formato") != FORMATO:
            return None
        return cls(conteudo)

    @property
    def resumo(self) -> dict:
        return self.conteudo.get("resumo", {})

    @property
    def fontes(self) -> list[dict]:
        return self.conteudo.get("fontes", [])

    def _procedimento(self, codigo: str) -> dict:
        info = self.procedimentos.get(codigo, {})
        ordem = {m: i for i, m in enumerate(_ORDEM_DO_MANUAL)}

        def com_url(lista: list[dict]) -> list[dict]:
            refs = []
            for r in lista:
                url = None
                if r.get("documento"):
                    url = _url_doc(r["documento"])
                elif r.get("pasta"):
                    url = f"{PREFIXO}/manual/" + urllib.parse.quote(r["pasta"], safe="/")
                refs.append({**r, "url": url})
            refs.sort(key=lambda r: ordem.get(r["manual"], len(ordem)))
            return refs

        refs = com_url(info.get("referencias", []))
        return {
            "indiretas": com_url(info.get("indiretas", [])),
            "codigo": codigo,
            "documento": info.get("documento"),
            "url": _url_doc(info["documento"]) if info.get("documento") else None,
            "titulo": info.get("titulo"),
            "assunto": _assunto(info.get("titulo"), codigo),
            "referencias": refs,
            "mensagens": self._mensagens_do.get(codigo, []),
        }

    def do_ata(self, ata: str) -> list[dict]:
        """Todos os procedimentos de um capítulo ("34"), em ordem."""
        return [self._procedimento(p) for p in sorted(self.procedimentos) if p[:3] == f"{ata}-"]

    def procurar(self, texto: str, limite: int = 10) -> list[Achado]:
        """Falhas cuja mensagem, código ou descrição é o que foi digitado (qualquer grafia);
        ou o procedimento pelo número. A consulta inteira precisa casar."""
        if not texto or len(texto) > 80:
            return []
        indices: list[int] = []
        for k in chaves(texto):
            for i in self._por_chave.get(k, []):
                if i not in indices:
                    indices.append(i)
        # a mesma falha vem às vezes da lista CAS e do índice de códigos: fica a mais
        # descritiva, com os procedimentos das duas
        escolhidas: list[dict] = []
        for i in indices:
            f = self.falhas[i]
            irma = next(
                (
                    x
                    for x in escolhidas
                    if f.get("codigo")
                    and x.get("codigo") == f.get("codigo")
                    and "codigo" in (x["tipo"], f["tipo"])
                ),
                None,
            )
            if irma is None:  # cópia: juntar não pode mexer no índice carregado
                escolhidas.append({**f, "procedimentos": list(f.get("procedimentos", []))})
                continue
            if irma["tipo"] == "codigo" and f["tipo"] != "codigo":
                irma.update({k: v for k, v in f.items() if k != "procedimentos"})
            procs = irma.setdefault("procedimentos", [])
            procs += [p for p in f.get("procedimentos", []) if p not in procs]
        achados = [
            Achado(f, [self._procedimento(p) for p in f.get("procedimentos", [])])
            for f in escolhidas[:limite]
        ]
        if not achados:
            for k in chaves(texto):
                proc = self._por_procedimento.get(k)
                if proc:
                    falhas = [f for f in self.falhas if proc in f.get("procedimentos", [])]
                    achados.append(
                        Achado(
                            {"tipo": "procedimento", "mensagem": proc, "falhas": falhas},
                            [self._procedimento(proc)],
                        )
                    )
                    break
        return achados

    def sugerir(self, texto: str, limite: int = MAX_SUGESTOES) -> list[str]:
        """Mensagens que começam com o que foi digitado ("ADC" → "ADC 001", "ADC 002"…)."""
        k = re.sub(r"[^A-Z0-9]", "", _sem_acento(texto or "").upper())
        if len(k) < 2:
            return []
        i = bisect.bisect_left(self._mensagens, (k, ""))
        vistas: list[str] = []
        while i < len(self._mensagens) and self._mensagens[i][0].startswith(k):
            if self._mensagens[i][1] not in vistas:
                vistas.append(self._mensagens[i][1])
            if len(vistas) >= limite:
                break
            i += 1
        return vistas
