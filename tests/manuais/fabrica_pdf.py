"""Fábrica de PDFs sintéticos para os testes (nenhum conteúdo de manual entra no Git).

Nada aqui vem de manual real: os textos são inventados e os nomes de pasta são fictícios.
A fábrica reproduz a ESTRUTURA medida no acervo:

- links para outro PDF como ação GoToR com /F em dicionário de arquivo (97% do acervo),
  GoToR com /F em texto simples, GoToR com destino explícito [página /Fit] e ação Launch;
- destinos nomeados em árvore /Names do catálogo, com os dois formatos de separador
  (hífen e o byte legado 0x19);
- link com caixa diferente da do arquivo, link para arquivo inexistente, PDF corrompido;
- arquivos auxiliares .xml e .title, ADM_*_PUB.xml, ADM_*_TREE.xml e os XML da raiz.

Uso em teste:  acervo = fabrica_pdf.criar_acervo(tmp_path)
Uso manual:    python tests/manuais/fabrica_pdf.py <pasta>   → acervo de teste
"""

from __future__ import annotations

import hashlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import pikepdf

LARGURA, ALTURA = 595, 842  # A4, em pontos
SEP = "\x19"  # separador legado nos destinos nomeados


# ----------------------------------------------------------------------------- baixo nível


def _cadeia(texto: str) -> str:
    """Texto → cadeia literal de PDF, com escape em octal do que não é imprimível."""
    partes = []
    for b in texto.encode("latin-1"):
        if b in (0x28, 0x29, 0x5C) or b < 0x20 or b > 0x7E:
            partes.append(f"\\{b:03o}")
        else:
            partes.append(chr(b))
    return "(" + "".join(partes) + ")"


def gotor(
    arquivo: str, destino: str | list | None = None, *, f_simples=False, nova_janela=False
) -> str:
    """Ação GoToR. `destino`: nome (texto), [índice de página, "/Fit"] ou None."""
    f = _cadeia(arquivo) if f_simples else f"<</Type/Filespec/F{_cadeia(arquivo)}>>"
    if isinstance(destino, str):
        d = "/D" + _cadeia(destino)
    elif isinstance(destino, list):
        d = f"/D[{destino[0]} {destino[1]}]"
    else:
        d = ""
    janela = "" if f_simples else f"/NewWindow {'true' if nova_janela else 'false'}"
    return f"<</S/GoToR/F {f}{d}{janela}>>"


def launch(arquivo: str) -> str:
    """Ação Launch apontando para outro arquivo (0,08% dos links do acervo)."""
    return f"<</S/Launch/F<</Type/Filespec/F{_cadeia(arquivo)}/UF{_cadeia(arquivo)}>>>>"


def goto(destino: str) -> str:
    """Link interno ao próprio PDF, por destino nomeado."""
    return f"<</S/GoTo/D{_cadeia(destino)}>>"


def uri(endereco: str) -> str:
    return f"<</S/URI/URI{_cadeia(endereco)}>>"


@dataclass
class Link:
    pagina: int  # 0 = primeira
    rotulo: str  # texto visível do link (sintético)
    acao: str  # dicionário de ação já em sintaxe PDF


def nova_pagina(doc: pikepdf.Pdf, largura: float = LARGURA, altura: float = ALTURA) -> pikepdf.Page:
    pagina = doc.add_blank_page(page_size=(largura, altura))
    pagina.obj.Resources = pikepdf.Object.parse(
        b"<</Font<</F1<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>>>>>"
    )
    return pagina


def desenhar(doc: pikepdf.Pdf, pagina: pikepdf.Page, comandos: str) -> None:
    pagina.contents_add(doc.make_stream(comandos.encode("latin-1")))


def texto(x: float, y: float, conteudo: str, corpo: float = 10) -> str:
    """Comando que escreve uma linha. Origem embaixo, à esquerda."""
    return f"BT /F1 {corpo:g} Tf {x:g} {y:g} Td {_cadeia(conteudo)} Tj ET\n"


def criar_pdf(
    caminho: Path,
    paginas: int,
    titulo: str,
    links: list[Link] | None = None,
    destinos: dict[str, tuple[int, float | None]] | None = None,
    linhas: list[str] | None = None,
) -> Path:
    """Gera um PDF sintético.

    `destinos`: {nome: (índice da página, y do ponto em coordenadas do PDF — origem embaixo)};
    y None grava o destino sem coordenadas. `linhas`: texto a mais na primeira página.
    Cada link ocupa uma linha da sua página; o retângulo clicável cobre o rótulo.
    """
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with pikepdf.new() as doc:
        for n in range(paginas):
            pagina = nova_pagina(doc)
            desenhar(
                doc,
                pagina,
                texto(72, ALTURA - 72, f"{titulo} - pagina {n + 1} de {paginas}", 14)
                + texto(
                    72,
                    ALTURA - 100,
                    f"texto sintetico de teste, marcador {titulo.lower()}-{n + 1}",
                ),
            )
        for i, linha in enumerate(linhas or []):
            desenhar(doc, doc.pages[0], texto(72, 342 - 16 * i, linha, 9))
        ocupadas: dict[int, int] = {}
        for link in links or []:
            pagina = doc.pages[link.pagina]
            i = ocupadas.get(link.pagina, 0)
            ocupadas[link.pagina] = i + 1
            topo = 150 + 34 * i  # distância do alto da página
            desenhar(doc, pagina, texto(72, ALTURA - (topo + 12), link.rotulo, 11))
            nota = pikepdf.Object.parse(
                f"<</Type/Annot/Subtype/Link/Rect[70 {ALTURA - (topo + 18)} 420 {ALTURA - topo}]"
                f"/Border[0 0 0]/A {link.acao}>>".encode("latin-1")
            )
            if "/Annots" not in pagina.obj:
                pagina.obj.Annots = pikepdf.Array()
            pagina.obj.Annots.append(doc.make_indirect(nota))
        if destinos:
            pares = pikepdf.Array()
            for nome, (p, y) in sorted(destinos.items(), key=lambda kv: kv[0].encode("latin-1")):
                ponto = [None, None, None] if y is None else [0, y, 0]
                pares.append(pikepdf.String(nome.encode("latin-1")))
                pares.append(
                    pikepdf.Array([doc.pages[p].obj, pikepdf.Name.XYZ, *ponto])
                )
            folha = doc.make_indirect(pikepdf.Dictionary(Names=pares))
            doc.Root.Names = doc.make_indirect(pikepdf.Dictionary(Dests=folha))
        doc.save(caminho)
    return caminho


def md5(caminho: Path) -> str:
    return hashlib.md5(caminho.read_bytes(), usedforsecurity=False).hexdigest()


def auxiliar_xml(
    pdf: Path,
    titulo: str,
    chg: str = "U",
    tr: bool | None = False,
    hash_: str | None = None,
    malformado: bool = False,
) -> Path:
    """Arquivo auxiliar .xml de mesmo nome, na forma das gerações ALX e PROG.

    `tr=None` omite o atributo is_tr (334 auxiliares do acervo não o têm). `malformado`
    reproduz os 12 auxiliares do acervo que não são XML válido, mas têm título e hash.
    """
    alvo = pdf.with_suffix(".xml")
    is_tr = "" if tr is None else f' is_tr="{"true" if tr else "false"}"'
    sujeira = " & <<" if malformado else ""
    alvo.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<metadata id="{pdf.stem}">\n'
        f'<file chg="{chg}" family="SINT" manual="SINT" pn="0000" tsn="1"{is_tr}>\n'
        f"<title>{titulo}</title>\n<hash>{hash_ or md5(pdf)}</hash>\n"
        f'<path uri="{pdf.name}"/>\n</file>\n'
        f"<data>texto sintetico{sujeira}</data>\n</metadata>\n",
        encoding="utf-8",
    )
    return alvo


def auxiliar_title(pdf: Path, titulo: str, revisado: bool = False, selo: str | None = None) -> Path:
    """Arquivo auxiliar .title (geração OPER), em cp1252: linha 2 = 'NOME.PDF título'."""
    alvo = pdf.with_suffix(".title")
    selo = selo or ("REVISED" if revisado else "UNCHANGED")
    alvo.write_bytes(f"1\r\n{pdf.name} {titulo}\r\n{selo}\r\n".encode("cp1252"))
    return alvo


def pub_xml(pasta: Path, tsn: int, revdate: str) -> Path:
    """ADM_<MANUAL>_PUB.xml, na forma do acervo: <publication><manual revdate tsn .../>."""
    alvo = pasta / f"ADM_{pasta.name}_PUB.xml"
    tipo = pasta.name.rsplit("_", 1)[0]
    alvo.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<publication>\n'
        f'<manual name="{tipo}" revdate="{revdate}" tsn="{tsn}" cusname="SINT" '
        f'pn="{pasta.name[-4:]}" version="1" family="SINT" label="">\n'
        "<title>Publicacao sintetica</title>\n</manual>\n</publication>\n",
        encoding="utf-8",
    )
    return alvo


def tree_xml(pasta: Path, capitulos: dict[str, str]) -> Path:
    """ADM_<MANUAL>_TREE.xml: <TIPO revdate tsn ...><folder label desc title_id/>...</TIPO>."""
    alvo = pasta / f"ADM_{pasta.name}_TREE.xml"
    tipo = pasta.name.rsplit("_", 1)[0]
    linhas = "".join(
        f'<folder label="{k}" desc="{v}" title_id="{i}"/>\n'
        for i, (k, v) in enumerate(capitulos.items())
    )
    alvo.write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<{tipo} revdate="20000101" tsn="0" '
        f'cusname="SINT" docnbr="0">\n{linhas}</{tipo}>\n',
        encoding="utf-8",
    )
    return alvo


def dupla_codificacao(texto: str, vezes: int = 1) -> str:
    """Reproduz o defeito de 128 nomes de capítulo do acervo: UTF-8 lido como cp1252."""
    for _ in range(vezes):
        texto = "".join(
            bytes([b]).decode("cp1252", errors="ignore") or chr(b) for b in texto.encode("utf-8")
        )
    return texto


def xml_da_raiz(pasta: Path, tipos: dict[str, tuple[str, str, str]]) -> None:
    """manual_type.xml e manual_details.xml. `tipos`: {tipo: (catid, part number, descrição)}."""
    pasta.mkdir(parents=True, exist_ok=True)
    t = "".join(
        f'<type typeid="{tipo}" catid="{catid}" initial_doc="" embManual="yes">\n</type>\n'
        for tipo, (catid, _pn, _d) in tipos.items()
    )
    (pasta / "manual_type.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<manual_type>\n{t}</manual_type>\n',
        encoding="utf-8",
    )
    d = "".join(
        f'<manual partnumber="{pn}" type="{tipo}">\n<custom-description>{desc}</custom-description>\n</manual>\n'
        for tipo, (_catid, pn, desc) in tipos.items()
    )
    (pasta / "manual_details.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<manuals>\n{d}</manuals>\n', encoding="utf-8"
    )


# ----------------------------------------------------------------------------- acervo de teste

# Caminhos, relativos à raiz do acervo sintético, usados pelos testes.
DOC_A = "MAN_A_0001/CHAPTER_01/DOC_A1.PDF"
DOC_B = "MAN_B_0002/CHAPTER_05/DOC_B1.PDF"
DOC_B2 = "MAN_B_0002/CHAPTER_05/DOC_B2.PDF"
DOC_CORROMPIDO = "MAN_A_0001/CHAPTER_01/CORROMPIDO.PDF"
DOC_ESPACO = "MAN_B_0002/CHAPTER 06/DOC COM ESPACO.PDF"

# Rótulos dos links de DOC_A (página 1), na ordem em que aparecem.
ROTULOS = {
    "exato": "1 GoToR exato",
    "prefixo": "2 GoToR por prefixo",
    "sep_no_link": "3 GoToR separador legado no link",
    "sep_no_destino": "4 GoToR separador legado no destino",
    "pagina": "5 GoToR destino explicito pagina 3",
    "caixa": "6 GoToR arquivo com caixa trocada",
    "ausente": "7 GoToR arquivo ausente",
    "sem_destino": "8 GoToR sem destino",
    "nao_achado": "9 GoToR destino inexistente",
    "launch": "10 Launch para outro PDF",
    "f_simples": "11 GoToR com F em texto simples",
    "espaco": "12 GoToR caminho com espaco",
    "interno": "13 GoTo interno",
    "web": "14 URI web",
    "nova_janela": "15 GoToR pedindo janela nova",
}


def criar_acervo(raiz: Path) -> Path:
    """Acervo sintético na estrutura de data/: duas pastas de manual lado a lado."""
    raiz = Path(raiz)
    rel_b = "../../MAN_B_0002/CHAPTER_05/DOC_B1.PDF"
    links_a = [
        Link(0, ROTULOS["exato"], gotor(rel_b, "REF-0001")),
        Link(0, ROTULOS["prefixo"], gotor(rel_b, "REF-0002")),  # só existem REF-0002-A e -B
        Link(0, ROTULOS["sep_no_link"], gotor(rel_b, f"SEC{SEP}ALFA")),  # no PDF: SEC-ALFA
        Link(0, ROTULOS["sep_no_destino"], gotor(rel_b, "SEC-BETA")),  # no PDF: SEC\x19BETA
        Link(0, ROTULOS["pagina"], gotor(rel_b, [2, "/Fit"])),
        Link(0, ROTULOS["caixa"], gotor("../../man_b_0002/chapter_05/doc_b1.pdf", "REF-0001")),
        Link(
            0,
            ROTULOS["ausente"],
            gotor("../../MAN_B_0002/CHAPTER_05/NAO_EXISTE_75-30-00.PDF", "REF-9"),
        ),
        Link(0, ROTULOS["sem_destino"], gotor(rel_b)),
        Link(0, ROTULOS["nao_achado"], gotor(rel_b, "REF-INEXISTENTE")),
        Link(0, ROTULOS["launch"], launch("../../MAN_B_0002/CHAPTER_05/DOC_B2.PDF")),
        Link(0, ROTULOS["f_simples"], gotor(rel_b, "REF-0001", f_simples=True)),
        Link(
            0, ROTULOS["espaco"], gotor("../../MAN_B_0002/CHAPTER 06/DOC COM ESPACO.PDF", "REF-E")
        ),
        Link(0, ROTULOS["interno"], goto("LOCAL-3")),
        Link(0, ROTULOS["web"], uri("http://exemplo.invalid/")),
        Link(0, ROTULOS["nova_janela"], gotor(rel_b, "REF-0001", nova_janela=True)),
    ]
    a = criar_pdf(raiz / DOC_A, 3, "Documento A1", links_a, {"LOCAL-3": (2, 500)})
    auxiliar_xml(a, "Documento sintético A1", chg="R")
    b = criar_pdf(
        raiz / DOC_B,
        5,
        "Documento B1",
        [Link(1, "volta para A1", gotor("../../MAN_A_0001/CHAPTER_01/DOC_A1.PDF", "LOCAL-3"))],
        {
            "REF-0001": (1, 400),
            "REF-0002-B": (3, 700),  # mesma página do -A, mais alto: a ordem não é alfabética
            "REF-0002-A": (3, 300),
            "REF-0002-C": (4, 800),
            "SEC-ALFA": (2, 600),
            f"SEC{SEP}BETA": (4, 250),
        },
    )
    auxiliar_xml(b, "Documento sintético B1", chg="N")
    b2 = criar_pdf(raiz / DOC_B2, 2, "Documento B2")
    auxiliar_xml(b2, "Documento sintético B2", hash_="0" * 32)  # hash divergente (RN-14)
    e = criar_pdf(raiz / DOC_ESPACO, 2, "Documento com espaco", destinos={"REF-E": (1, 420)})
    auxiliar_title(e, "Documento sintético com espaço", revisado=True)
    corrompido = raiz / DOC_CORROMPIDO
    corrompido.write_bytes(b"%PDF-1.4\nisto nao e um PDF valido\n")  # E-02
    for pasta, tsn, data in (("MAN_A_0001", 3, "20200102"), ("MAN_B_0002", 7, "20190315")):
        pub_xml(raiz / pasta, tsn, data)
    tree_xml(raiz / "MAN_A_0001", {"CHAPTER_01": "01 - Capítulo sintético"})
    tree_xml(
        raiz / "MAN_B_0002", {"CHAPTER_05": "05 - Outro capítulo", "CHAPTER 06": "06 - Com espaço"}
    )
    xml_da_raiz(
        raiz,
        {
            "MAN_A": ("1", "0001", "Manual sintético A"),
            "MAN_B": ("7", "0002", "Manual sintético B"),
            "CMM_Y": ("3", "0003", "Manual sintético de componente"),
            "BS_Z": ("4", "0000", "Boletins sintéticos"),
        },
    )
    _acervo_do_catalogo(raiz)
    return raiz


# Manuais e arquivos que exercitam o catálogo (RN-01 a RN-07, RN-11, E-03 a E-05, E-19).
CMM = "CMM_Y_0003"
DOC_ORDEM = (  # ordem esperada (RN-05) dos documentos de CMM_Y_0003/CMM_Y/010_PARTE
    "010-OMEGA.PDF",
    "020-ZETA.PDF",
    "DOC_2.PDF",
    "DOC_10.PDF",
)
CAP_ORDEM = (
    "CMM_Y/010_PARTE",
    "CMM_Y/020_PARTE",
    "CMM_Y/CHAPTER_2",
    "CMM_Y/CHAPTER_10",
    "CMM_Y/EXTRA",
)
NOME_CORROMPIDO = "Índice de peças"  # gravado no TREE.xml duas vezes codificado
BOLETINS = "BS_Z_0000"
SEM_TIPO = "SEM_TIPO_9999"
AVULSO = "AVULSO.PDF"
MTIME_SEM_TIPO = 1396526400.0  # 03/04/2014 12:00 UTC — RN-06, nível 3


def _acervo_do_catalogo(raiz: Path) -> None:
    cmm = raiz / CMM
    parte = cmm / "CMM_Y" / "010_PARTE"
    # criados fora de ordem, para que a ordem venha da RN-05 e não do disco
    for nome in reversed(DOC_ORDEM):
        criar_pdf(parte / nome, 1, f"Componente {nome[:-4]}")
    auxiliar_xml(parte / "010-OMEGA.PDF", "Omega &amp; companhia", chg="N", tr=True)
    auxiliar_xml(parte / "020-ZETA.PDF", "Zeta sintético", chg="0", tr=None)  # chg fora do padrão
    auxiliar_xml(parte / "DOC_2.PDF", "Documento dois", chg="R", malformado=True)
    auxiliar_title(parte / "DOC_10.PDF", "Documento dez", selo="NEW")
    for cap in CAP_ORDEM[1:]:
        pdf = criar_pdf(cmm / cap / "DOC.PDF", 1, f"Capitulo {cap}")
        auxiliar_xml(pdf, f"Documento de {cap.rsplit('/', 1)[-1]}")
    (cmm / "index_2.0").mkdir()
    (cmm / "index_2.0" / "segments.gen").write_bytes(b"lucene do legado")  # não é documento
    (parte / "._DOC_2.PDF").write_bytes(b"AppleDouble")  # oculto: não é documento (RN-01)
    (parte / "notas.ini").write_text("[x]\n", encoding="cp1252")
    pub_xml(cmm, 12, "20200617")
    tree_xml(
        cmm,
        {
            "CMM_Y": dupla_codificacao(NOME_CORROMPIDO, 2),
            "CMM_Y/010_PARTE": "010 - Primeira parte",
            "CMM_Y/CHAPTER_2": "Capítulo 2",
        },
    )

    bs = criar_pdf(raiz / BOLETINS / "BS" / "BS_001.PDF", 1, "Boletim 1")
    auxiliar_title(bs, "Boletim sintético um", revisado=True)
    (raiz / "version").mkdir(exist_ok=True)
    (raiz / "version" / f"{BOLETINS}.txt").write_bytes(b"Rev. N/A\r\nData: 03/31/2014\r\nTR: \r\n")

    sem = criar_pdf(raiz / SEM_TIPO / "PASTA" / "SEM_AUXILIAR_76-12-51.PDF", 1, "Sem auxiliar")
    os.utime(sem, (MTIME_SEM_TIPO, MTIME_SEM_TIPO))
    criar_pdf(raiz / AVULSO, 1, "Avulso")  # E-05
    (raiz / "Vazio_0004" / "CHAPTER_01").mkdir(parents=True)  # pasta sem PDF não é manual


# ----------------------------------------------------------------------------- mídia legada de teste


def _manual(
    pasta: Path,
    n_pdfs: int,
    auxiliar: str,
    pub: tuple[int, str] | None = None,
    mtime: float | None = None,
) -> None:
    for i in range(n_pdfs):
        pdf = criar_pdf(pasta / "CHAPTER_01" / f"DOC_{i + 1}.PDF", 1, f"{pasta.name} doc {i + 1}")
        (auxiliar_xml if auxiliar == "xml" else auxiliar_title)(pdf, f"Documento {i + 1}")
        if mtime:
            os.utime(pdf, (mtime, mtime))
    if pub:
        pub_xml(pasta, *pub)


def _version(pasta: Path, nome: str, rev: str, data: str | None, rotulo: str = "Date") -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    linha = f"{rotulo}: {data}\r\n" if data else ""
    (pasta / f"{nome}.txt").write_bytes(f"Rev. {rev}\r\n{linha}TR: \r\n".encode("cp1252"))


def criar_midia_legada(raiz: Path) -> Path:
    """Mídia sintética com as três gerações, na estrutura de 02-ACERVO §2.

    | manual        | ALX            | PROG                  | OPER                      |
    | MAN_X_1111    | TSN 5 · 3 PDFs | Rev. 10 · 2 PDFs      | Rev. 08 · 4 PDFs          |
    | VOO_OP_0001   | —              | TSN 3 · 2 PDFs        | Rev. 02 · 1 PDF           |
    | BO_314PT      | —              | TSN 5 · 1 PDF         | BO_314PT_0000 · Rev. 00   |
    | 1BS_ALX_0000  | —              | —                     | Rev. N/A, "Data:" · 2 PDFs|
    | 5NPO_ALX_0000 | —              | —                     | sem version · 1 PDF       |
    | SEM_TIPO_9999 | —              | —                     | fora de manual_type.xml   |
    """
    raiz = Path(raiz)
    alx = raiz / "Program/Data/Data-ALX/Data"
    prog = raiz / "Program/Data"
    oper = raiz / "Program_Operational/Data"
    tipos = {
        "MAN_X": ("1", "1111", "Manual sintético X"),
        "VOO_OP": ("7", "0001", "Manual de operação sintético"),
        "BO_314PT": ("7", "0000", "Boletins operacionais sintéticos"),
        "1BS_ALX": ("4", "0000", "Boletim de serviço sintético"),
        "5NPO_ALX": ("5", "0000", "Notícias sintéticas"),
    }
    xml_da_raiz(alx, tipos)
    xml_da_raiz(prog, tipos)

    _manual(alx / "MAN_X_1111", 3, "xml", pub=(5, "20200102"))
    _manual(prog / "MAN_X_1111", 2, "title")
    _version(raiz / "Program/version", "MAN_X_1111", "10", "06/19/2015")
    _manual(oper / "MAN_X_1111", 4, "title")
    _version(raiz / "Program_Operational/version", "MAN_X_1111", "08", "10/21/2013")

    _manual(prog / "VOO_OP_0001", 2, "xml", pub=(3, "20190522"))
    _manual(oper / "VOO_OP_0001", 1, "title")
    _version(raiz / "Program_Operational/version", "VOO_OP_0001", "02", "05/27/2013")

    _manual(prog / "BO_314PT", 1, "xml", pub=(5, "20190529"))
    _manual(oper / "BO_314PT_0000", 1, "title")
    _version(raiz / "Program_Operational/version", "BO_314PT_0000", "00", "03/28/2014")

    _manual(oper / "1BS_ALX_0000", 2, "title")
    _version(
        raiz / "Program_Operational/version", "1BS_ALX_0000", "N/A", "03/31/2014", rotulo="Data"
    )
    _manual(oper / "5NPO_ALX_0000", 1, "title", mtime=1396526400.0)  # 03/04/2014 12:00 UTC
    _manual(oper / "SEM_TIPO_9999", 1, "title")
    _version(raiz / "Program_Operational/version", "SEM_TIPO_9999", "01", None)
    (oper / "1BS_ALX_0000" / ".DS_Store").write_bytes(b"lixo do Finder")
    return raiz


if __name__ == "__main__":
    destino = Path(sys.argv[1] if len(sys.argv) > 1 else "acervo-sintetico")
    criar_acervo(destino)
    print(f"Acervo sintético em {destino.resolve()}")
