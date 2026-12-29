"""Gera os modelos em PDF dos relatórios semanal e mensal, com dados fictícios.

É só uma amostra do visual: não lê o banco nem faz parte do sistema. Os PDFs ficam fora
do Git, e este arquivo permite refazê-los:

    venv/bin/python docs/backlog/mockups/relatorios/gerar_modelos.py

Proposta: docs/backlog/Melhorias Futuras/relatorios_periodicos.md
"""

from collections import Counter
from datetime import date, timedelta
from pathlib import Path as Pasta

from reportlab.graphics.shapes import Drawing, Line, Path, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import BaseDocTemplate, Frame, PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle

SAIDA = Pasta(__file__).parent
C = colors.HexColor
TINTA, SUAVE, LINHA, FUNDO, ESCURO = C("#1e293b"), C("#5b6779"), C("#e2e8f0"), C("#f4f6f9"), C("#0f172a")
AZUL, LARANJA, ALERTA = C("#257de0"), C("#f47230"), C("#b42318")
COR = {"ELT": C("#059669"), "ELE": C("#eab308")}
NOME = {"ELT": "Eletrônica", "ELE": "Elétrica"}
LARG = A4[0] - 30 * mm


# ---------------------------------------------------------------- dados fictícios
def d(dia, mes=2):
    return date(2027, mes, dia)


INI, FIM = d(1), d(28)
SEM = [(d(1 + 7 * i), d(7 + 7 * i)) for i in range(4)]
P = [  # código, oficinas, aeronave, sistema, problema, aberta, resolvida
    ("012/ELT/27", "ELT", "9907", "Navegação", "GPS perde sinal em voo", d(19, 1), d(9)),
    ("015/ELT/27", "ELT", "9915", "Aviônico integrado", "CMFD 2 apaga de forma intermitente", d(26, 1), None),
    ("016/ELT/27", "ELT", "9903", "Comunicação", "VUHF-2 sem transmissão", d(29, 1), d(3)),
    ("017/ELT/27", "ELT", "9911", "Comunicação", "Ruído no áudio entre os postos", d(2), d(4)),
    ("018/ELT/27", "ELT", "9918", "Navegação", "Transponder não responde", d(3), d(5)),
    ("019/ELT/27", "ELT", "9905", "Aviônico integrado", "Teclas do UFCP sem resposta", d(5), d(12)),
    ("020/ELT/27", "ELT", "9912", "Gravação de imagens", "DVR não grava", d(8), d(10)),
    ("021/ELT/27", "ELT", "9920", "Comunicação", "VUHF-1 com recepção fraca", d(10), d(11)),
    ("022/ELT/27", "ELT", "9902", "Navegação", "ADF com indicação errática", d(11), d(17)),
    ("023/ELT/27", "ELT", "9907", "Comunicação", "VUHF-1 sem transmissão", d(15), d(18)),
    ("024/ELT/27", "ELT", "9916", "Aviônico integrado", "PDU sem brilho", d(17), None),
    ("025/ELT/27", "ELT", "9909", "Navegação", "EGIR falha no alinhamento", d(18), d(24)),
    ("026/ELT/27", "ELT", "9921", "Comunicação", "Botão de transmissão intermitente", d(22), d(23)),
    (
        "027/ELT/27",
        "ELT ELE",
        "9910",
        "Aviônico integrado",
        "MDP reinicia em voo; suspeita de alimentação",
        d(23),
        None,
    ),
    ("028/ELT/27", "ELT", "9906", "Navegação", "Stormscope sem indicação", d(24), d(26)),
    ("029/ELT/27", "ELT", "9904", "Comunicação", "VUHF-2 com chiado", d(25), None),
    ("004/ELE/27", "ELE", "9914", "Sistema elétrico", "Gerador não alimenta a barra", d(21, 1), None),
    ("006/ELE/27", "ELE", "9919", "Iluminação", "Luz de navegação esquerda apagada", d(28, 1), d(2)),
    ("007/ELE/27", "ELE", "9908", "Sistema elétrico", "Bateria não mantém carga", d(2), d(5)),
    ("008/ELE/27", "ELE", "9901", "Iluminação", "Farol de pouso intermitente", d(4), d(5)),
    ("009/ELE/27", "ELE", "9917", "Partida", "Motor de partida não aciona", d(9), d(16)),
    ("010/ELE/27", "ELE", "9906", "Sistema elétrico", "Barra de emergência sem tensão", d(12), d(19)),
    ("011/ELE/27", "ELE", "9920", "Iluminação", "Luz anticolisão apagada", d(16), d(17)),
    ("012/ELE/27", "ELE", "9903", "Iluminação", "Iluminação do painel falhando", d(19), d(22)),
    ("013/ELE/27", "ELE", "9911", "Sistema elétrico", "Disjuntor do inversor desarma", d(22), d(25)),
    ("014/ELE/27", "ELE", "9902", "Sistema elétrico", "Gerador com tensão oscilando", d(26), None),
]
P = [dict(zip("cod ofs anv sis desc ab re".split(), p, strict=True)) for p in P]

VENC = {  # item, aeronave, controle, data
    "ELT": [
        ("VADR", "9916", "CRI", d(22)),
        ("BEACON", "9903", "RBA", d(6, 3)),
        ("EGIR", "9920", "TLV", d(14, 3)),
        ("VUHF-1", "9911", "CRI", d(25, 3)),
    ],
    "ELE": [("Bateria principal", "9906", "TBO", d(4, 3)), ("Gerador de partida", "9921", "TBO", d(18, 3))],
}
EXECUTADOS = {"ELT": 4, "ELE": 3}
PED = {  # material, aeronave, número da emergência (ou None), pedido, atendido
    "ELT": [
        ("CMFD", "9915", "E-007", d(27, 1), None),
        ("PDU", "9916", None, d(18), None),
        ("Teclado do UFCP", "9905", "E-009", d(5), d(11)),
        ("Antena do ADF", "9902", None, d(11), d(16)),
    ],
    "ELE": [
        ("Regulador de tensão", "9914", "E-005", d(22, 1), None),
        ("Lâmpada do farol", "9901", None, d(24), None),
        ("Bateria principal", "9908", None, d(2), d(4)),
        ("Motor de partida", "9917", "E-010", d(9), d(15)),
    ],
}
MILITARES = {"ELT": 9, "ELE": 7}
EV = {  # quem (sem nome), motivo, início, fim
    "ELT": [(1, "Férias", d(1), d(12)), (2, "Férias", d(18), d(9, 3))]
    + [
        (q, "Serviço", x, x)
        for q, x in (
            (3, d(3)),
            (4, d(5)),
            (5, d(9)),
            (6, d(12)),
            (7, d(16)),
            (8, d(19)),
            (9, d(23)),
            (3, d(25)),
            (5, d(2, 3)),
            (6, d(4, 3)),
        )
    ]
    + [(q, "Outros motivos", x, x) for q, x in ((8, d(3)), (6, d(10)), (7, d(24)))],
    "ELE": [(1, "Férias", d(8), d(26)), (2, "Férias", d(1, 3), d(12, 3))]
    + [
        (q, "Serviço", x, x)
        for q, x in ((2, d(2)), (3, d(4)), (4, d(10)), (5, d(11)), (6, d(17)), (7, d(22)), (2, d(24)), (3, d(3, 3)))
    ]
    + [(q, "Outros motivos", x, x) for q, x in ((3, d(18)), (5, d(23)))],
}
JAN = {"ELT": dict(ab=16, re=15, tm=5.1, eme=5, exe=3, ef=84), "ELE": dict(ab=6, re=5, tm=4.6, eme=3, exe=2, ef=80)}
JSIS = {
    "ELT": {"Comunicação": 6, "Navegação": 5, "Aviônico integrado": 4, "Gravação de imagens": 1},
    "ELE": {"Sistema elétrico": 3, "Iluminação": 2, "Partida": 1},
}

# ---------------------------------------------------------------- contas
OFS = ("ELT", "ELE")


def da(of, itens=P):
    return [p for p in itens if of is None or of in p["ofs"].split()]


def abertas_em(dia, of=None):
    return [p for p in da(of) if p["ab"] <= dia and (p["re"] is None or p["re"] > dia)]


def novas(a, b, of=None):
    return [p for p in da(of) if a <= p["ab"] <= b]


def resolvidas(a, b, of=None):
    return [p for p in da(of) if p["re"] and a <= p["re"] <= b]


def tempo(itens):
    return sum((p["re"] - p["ab"]).days for p in itens) / len(itens)


def uteis(a, b):
    return [x for x in (a + timedelta(n) for n in range((b - a).days + 1)) if x.weekday() < 5]


def ausentes(of, dia):
    return {q: m for q, m, i, f in EV[of] if i <= dia <= f}


def presentes(of, a, b):
    ds = uteis(a, b)
    return sum(MILITARES[of] - len(ausentes(of, x)) for x in ds) / len(ds)


def efetivo(a, b, ofs=OFS):
    return 100 * sum(presentes(o, a, b) for o in ofs) / sum(MILITARES[o] for o in ofs)


def motivos(of, a, b):
    r = {}
    for x in uteis(a, b):
        for q, m in ausentes(of, x).items():
            r.setdefault(m, []).append(q)
    return {m: (len(set(r[m])), len(r[m])) for m in ("Férias", "Serviço", "Outros motivos") if m in r}


def previsto(of, a, b):
    frase = {"Férias": "em férias", "Serviço": "de serviço", "Outros motivos": "por outros motivos"}
    return ", ".join(f"{v[0]} {frase[k]}" for k, v in motivos(of, a, b).items()) or "nenhuma ausência"


def vencidos(of):
    return [v for v in VENC[of] if v[3] <= FIM]


def vencer(of):
    return [v for v in VENC[of] if FIM < v[3] <= FIM + timedelta(30)]


def pend(of, dia=None):
    dia = dia or FIM
    return sorted(
        [p for p in PED[of] if p[3] <= dia and (p[4] is None or p[4] > dia)], key=lambda p: (p[2] is None, p[3])
    )


def emerg(of, dia=None):
    return [p for p in pend(of, dia) if p[2]]


def s2(f):
    return [x for o in OFS for x in f(o)]


def dt(x):
    return x.strftime("%d/%m")


def num(x):
    return f"{x:.1f}".replace(".", ",")


def pct(x):
    return f"{round(x)}%"


def pl(n, um, mais):
    return f"{n} {um if n == 1 else mais}"


def espera(p):
    return (FIM - p[3]).days


# ---------------------------------------------------------------- peças visuais
def st(nome, tam=8.5, cor=TINTA, fonte="Helvetica", **k):
    return ParagraphStyle(nome, fontName=fonte, fontSize=tam, leading=k.pop("leading", tam * 1.3), textColor=cor, **k)


T, TB = st("t"), st("tb", fonte="Helvetica-Bold")
TD, TDB = st("td", alignment=2), st("tdb", fonte="Helvetica-Bold", alignment=2)
CAB, CABD = st("cab", 7.5, SUAVE), st("cabd", 7.5, SUAVE, alignment=2)
H2, H3 = st("h2", 12, fonte="Helvetica-Bold"), st("h3", 9.5, fonte="Helvetica-Bold", spaceBefore=1, spaceAfter=2)
NOTA, TEXTO = st("nota", 7.5, SUAVE), st("texto", 9.5, leading=13.5)


def tabela(cab, linhas, larg, direita=(), negrito=(), pad=2.6, vazio="Nada no período."):
    dados = [[Paragraph(c, CABD if i in direita else CAB) for i, c in enumerate(cab)]]
    for linha in linhas:
        dados.append(
            [
                x
                if not isinstance(x, (str, int))
                else Paragraph(
                    str(x), {(0, 0): T, (0, 1): TB, (1, 0): TD, (1, 1): TDB}[(int(i in direita), int(i in negrito))]
                )
                for i, x in enumerate(linha)
            ]
        )
    if not linhas:
        dados.append([Paragraph(vazio, NOTA)] + [""] * (len(cab) - 1))
    t = Table(dados, colWidths=larg, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, C("#94a3b8")),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINHA),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), pad),
                ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ]
            + ([("SPAN", (0, 1), (-1, 1))] if not linhas else [])
        )
    )
    return t


def cartoes(itens):
    v, r = st("v", 19, fonte="Helvetica-Bold", leading=23), st("r", 8, SUAVE)
    larg, vao = (LARG - 3 * mm * (len(itens) - 1)) / len(itens), 3 * mm
    linha, cols, est = (
        [],
        [],
        [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ],
    )
    for i, (rot, val, sub) in enumerate(itens):
        if i:
            linha.append("")
            cols.append(vao)
        est.append(("BACKGROUND", (len(linha), 0), (len(linha), 0), FUNDO))
        linha.append([Paragraph(rot, r), Paragraph(val, v), Paragraph(sub, r)])
        cols.append(larg)
    return Table([linha], colWidths=cols, style=TableStyle(est))


def lado(a, b, prop=0.5, vao=6 * mm):
    la = (LARG - vao) * prop
    return Table(
        [[a, "", b]],
        colWidths=[la, vao, LARG - vao - la],
        style=TableStyle(
            [("VALIGN", (0, 0), (-1, -1), "TOP")]
            + [(x, (0, 0), (-1, -1), 0) for x in ("LEFTPADDING", "RIGHTPADDING", "TOPPADDING", "BOTTOMPADDING")]
        ),
    )


META = (LARG - 6 * mm) / 2


def faixa(of, extra=""):
    t = Table(
        [["", Paragraph(f'{NOME[of]} <font size="9" color="#5b6779">({of}){extra}</font>', H2)]],
        colWidths=[1.6 * mm, LARG - 1.6 * mm],
    )
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), COR[of]),
                ("LEFTPADDING", (1, 0), (1, 0), 7),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def topo_redondo(x, y, w, h, r=3):
    r = min(r, h)
    k = r * 0.45
    p = Path(fillColor=None, strokeColor=None)
    p.moveTo(x, y)
    p.lineTo(x, y + h - r)
    p.curveTo(x, y + h - k, x + k, y + h, x + r, y + h)
    p.lineTo(x + w - r, y + h)
    p.curveTo(x + w - k, y + h, x + w, y + h - k, x + w, y + h - r)
    p.lineTo(x + w, y)
    p.closePath()
    return p


def colunas(rotulos, series, larg, alt=92, maximo=None, fmt=str):
    """Colunas com o valor em cima; legenda só com duas séries."""
    g, base = Drawing(larg, alt), 14
    leg = 14 if len(series) > 1 else 0
    util = alt - base - leg - 13
    mx = maximo or max(max(v) for _, _, v in series)
    banda, w = larg / len(rotulos), 20
    g.add(Line(0, base, larg, base, strokeColor=C("#94a3b8"), strokeWidth=0.6))
    for i, r in enumerate(rotulos):
        tot = w * len(series) + 2 * (len(series) - 1)
        x0 = i * banda + (banda - tot) / 2
        for j, (_, cor, v) in enumerate(series):
            x, h = x0 + j * (w + 2), util * v[i] / mx
            if h:
                p = topo_redondo(x, base, w, h)
                p.fillColor = cor
                g.add(p)
            g.add(
                String(
                    x + w / 2,
                    base + h + 3,
                    fmt(v[i]),
                    textAnchor="middle",
                    fontName="Helvetica-Bold",
                    fontSize=8,
                    fillColor=TINTA,
                )
            )
        g.add(
            String(
                i * banda + banda / 2, 3, r, textAnchor="middle", fontName="Helvetica", fontSize=7.5, fillColor=SUAVE
            )
        )
    if leg:
        x = 0
        for n, cor, _ in series:
            g.add(Rect(x, alt - 9, 7, 7, fillColor=cor, strokeColor=None))
            g.add(String(x + 10, alt - 8.5, n, fontName="Helvetica", fontSize=8, fillColor=TINTA))
            x += 10 + stringWidth(n, "Helvetica", 8) + 14
    return g


def barras(itens, larg, fmt=str, passo=17, rot=92, mx=None):
    g = Drawing(larg, passo * len(itens))
    mx = mx or max(v for _, v in itens)
    util = larg - rot - 28
    for i, (n, v) in enumerate(itens):
        y = passo * (len(itens) - 1 - i) + 3
        w = max(util * v / mx, 1)
        g.add(String(0, y + 2.5, n, fontName="Helvetica", fontSize=8.5, fillColor=TINTA))
        r = min(3, w)
        k = r * 0.45
        p = Path(fillColor=AZUL, strokeColor=None)
        p.moveTo(rot, y)
        p.lineTo(rot + w - r, y)
        p.curveTo(rot + w - k, y, rot + w, y + k, rot + w, y + r)
        p.lineTo(rot + w, y + 10 - r)
        p.curveTo(rot + w, y + 10 - k, rot + w - k, y + 10, rot + w - r, y + 10)
        p.lineTo(rot, y + 10)
        p.closePath()
        g.add(p)
        g.add(String(rot + w + 4, y + 2, fmt(v), fontName="Helvetica-Bold", fontSize=8.5, fillColor=TINTA))
    return g


def observacoes(titulo, texto, alt=None):
    t = Table(
        [[[Paragraph(titulo, H3), Paragraph(texto, st("o", 9, leading=12.5))]]], colWidths=[LARG], rowHeights=[alt]
    )
    t.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.7, C("#94a3b8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return t


def documento(arq, titulo, periodo, historia):
    def pagina(c, doc):
        w, h = A4
        c.saveState()
        c.setFillColor(ESCURO)
        c.rect(0, h - 23 * mm, w, 23 * mm, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 15)
        c.drawString(15 * mm, h - 11 * mm, titulo)
        c.setFont("Helvetica", 9.5)
        c.setFillColor(C("#cbd5e1"))
        c.drawString(15 * mm, h - 17.5 * mm, periodo)
        c.drawRightString(w - 15 * mm, h - 17.5 * mm, "Oficinas ELT e ELE  ·  [nome da unidade]")
        s = "MODELO: DADOS FICTÍCIOS"
        tw = stringWidth(s, "Helvetica-Bold", 8)
        c.setFillColor(C("#fde68a"))
        c.roundRect(w - 15 * mm - tw - 10, h - 12 * mm, tw + 10, 14, 3, stroke=0, fill=1)
        c.setFillColor(C("#713f12"))
        c.setFont("Helvetica-Bold", 8)
        c.drawString(w - 15 * mm - tw - 5, h - 12 * mm + 4.3, s)
        c.setFillColor(SUAVE)
        c.setFont("Helvetica", 7.5)
        c.drawString(15 * mm, 8 * mm, "SAA29  ·  Emitido em 01/03/2027  ·  Modelo com dados fictícios")
        c.drawRightString(w - 15 * mm, 8 * mm, f"Página {doc.page}")
        c.restoreState()

    doc = BaseDocTemplate(
        str(arq),
        pagesize=A4,
        title=f"{titulo} (modelo)",
        author="SAA29",
        subject="Modelo com dados fictícios",
        lang="pt-BR",
    )
    doc.addPageTemplates(
        PageTemplate(
            "p", [Frame(15 * mm, 13 * mm, LARG, A4[1] - 23 * mm - 13 * mm - 4 * mm, 0, 0, 0, 0)], onPage=pagina
        )
    )
    doc.build(historia)


def tab_panes(of, pad=2.6):
    ls = []
    for p in sorted(abertas_em(FIM, of), key=lambda p: p["ab"]):
        n = (FIM - p["ab"]).days
        ls.append(
            [
                p["cod"],
                p["anv"],
                p["sis"],
                p["desc"] + (' <font color="#5b6779">(em conjunto)</font>' if " " in p["ofs"] else ""),
                dt(p["ab"]),
                f'<font color="#b42318">{n}</font>' if n > 30 else str(n),
            ]
        )
    return tabela(
        ["Pane", "Aeronave", "Sistema", "Problema", "Aberta em", "Dias"],
        ls,
        [21 * mm, 16 * mm, 30 * mm, LARG - 95 * mm, 17 * mm, 11 * mm],
        direita=(5,),
        negrito=(5,),
        pad=pad,
    )


def tab_venc(of, pad=2.6):
    ls = [
        [v[0], v[1], v[2], f'<font color="#b42318"><b>Venceu {dt(v[3])}</b></font>' if v[3] <= FIM else dt(v[3])]
        for v in vencidos(of) + vencer(of)
    ]
    return tabela(
        ["Item", "Aeronave", "Controle", "Vencimento"], ls, [META - 57 * mm, 16 * mm, 15 * mm, 26 * mm], pad=pad
    )


def TIPO(p):
    return f'<font color="#b42318"><b>Emergência</b></font> {p[2]}' if p[2] else "Normal"


def tab_ped(of, pad=2.6):
    return tabela(
        ["Material", "Aeronave", "Tipo", "Dias"],
        [[p[0], p[1], TIPO(p), str(espera(p))] for p in pend(of)],
        [META - 55 * mm, 16 * mm, 29 * mm, 10 * mm],
        direita=(3,),
        negrito=(3,),
        pad=pad,
        vazio="Nenhum pedido pendente.",
    )


SO_UMA = "A pane das duas oficinas aparece nas duas colunas e conta uma vez só no total."
SEG_SEX = "Média de segunda a sexta, pelos lançamentos do Calendário."


def sp(n):
    return Spacer(1, n * mm)


# ---------------------------------------------------------------- semanal
def semanal():
    a, b = SEM[3]
    ant = a - timedelta(1)
    ab, re = novas(a, b), resolvidas(a, b)
    eme = sorted(s2(emerg), key=lambda p: p[3])
    velha = eme[0]
    dif = len(abertas_em(b)) - len(abertas_em(ant))
    h = [
        Paragraph(
            f"A semana fechou com <b>{len(abertas_em(b))} panes em aberto</b>, {abs(dif)} a {'mais' if dif > 0 else 'menos'} que na anterior: entraram {len(ab)} e {len(re)} foram resolvidas. "
            f"Há <b>{len(eme)} emergências de material pendentes</b>; a mais antiga ({velha[0].lower()} da {velha[1]}) espera há {espera(velha)} dias.",
            TEXTO,
        ),
        sp(2.5),
        cartoes(
            [
                ("Panes em aberto", str(len(abertas_em(b))), f"semana anterior: {len(abertas_em(ant))}"),
                ("Panes resolvidas", str(len(re)), f"{len(ab)} abertas na semana"),
                ("Emergências", str(len(eme)), f"mais antiga: {espera(velha)} dias"),
                ("Controles vencidos", str(len(s2(vencidos))), f"{len(s2(vencer))} vencem em 30 dias"),
                ("Efetivo disponível", pct(efetivo(a, b)), f"semana anterior: {pct(efetivo(*SEM[2]))}"),
            ]
        ),
        sp(2.5),
    ]

    def L(nome, f, tot=None):
        return [
            nome,
            str(f("ELT")),
            str(f("ELE")),
            str(tot if tot is not None else f("ELT") + f("ELE")),
        ]

    c = (LARG - 68 * mm) / 3

    def ef(o):
        return f"{num(presentes(o, a, b))} de {MILITARES[o]}"

    h += [
        tabela(
            ["Por oficina", "Eletrônica (ELT)", "Elétrica (ELE)", "Total"],
            [
                L("Panes em aberto", lambda o: len(abertas_em(b, o)), len(abertas_em(b))),
                L("Panes abertas na semana", lambda o: len(novas(a, b, o)), len(ab)),
                L("Panes resolvidas na semana", lambda o: len(resolvidas(a, b, o)), len(re)),
                L(
                    "Pedidos pendentes (emergências)",
                    lambda o: f"{len(pend(o))} ({len(emerg(o))})",
                    f"{len(s2(pend))} ({len(eme)})",
                ),
                L(
                    "Militares disponíveis por dia",
                    ef,
                    f"{num(sum(presentes(o, a, b) for o in OFS))} de {sum(MILITARES.values())}",
                ),
            ],
            [68 * mm, c, c, c],
            direita=(1, 2, 3),
            negrito=(3,),
            pad=2,
        ),
        sp(1),
        Paragraph(f"{SO_UMA} Efetivo: média de segunda a sexta, pelo Calendário.", NOTA),
        sp(2.5),
    ]
    prox = (b + timedelta(1), b + timedelta(7))
    for of in OFS:
        h += [
            faixa(of),
            Paragraph("Panes em aberto", H3),
            tab_panes(of, 2),
            sp(1.5),
            lado(
                [Paragraph("Pedidos de material pendentes", H3), tab_ped(of, 2)],
                [Paragraph("Controles vencidos e a vencer em 30 dias", H3), tab_venc(of, 2)],
            ),
            sp(1.5),
            Paragraph(f"<b>Efetivo na próxima semana:</b> {previsto(of, *prox)}, de {MILITARES[of]} militares.", T),
            sp(3),
        ]
    h += [
        observacoes(
            "Observações do encarregado",
            "<i>Exemplo de texto, escrito por você antes de fechar o relatório:</i> as panes da 9914 e da 9915 só saem com a chegada do material "
            "pedido em emergência. O VADR da 9916 será trocado na próxima semana.",
        ),
        sp(3),
        Paragraph("Elaborado por: [posto e nome do encarregado]", T),
    ]
    documento(
        f"{SAIDA}/modelo_relatorio_semanal.pdf",
        "Relatório semanal de manutenção",
        "Semana de 22 a 28 de fevereiro de 2027",
        h,
    )


# ---------------------------------------------------------------- mensal
SEMS = [f"{x.day} a {y.day}/02" for x, y in SEM]


def graf_panes(of=None):
    return colunas(
        SEMS,
        [
            ("Abertas", LARANJA, [len(novas(x, y, of)) for x, y in SEM]),
            ("Resolvidas", AZUL, [len(resolvidas(x, y, of)) for x, y in SEM]),
        ],
        META,
        100,
    )


def mensal():
    ab, re = novas(INI, FIM), resolvidas(INI, FIM)
    tm = tempo(re)
    fj = INI - timedelta(1)
    jab, jre = (sum(JAN[o][k] for o in OFS) for k in ("ab", "re"))
    jtm = sum(JAN[o]["tm"] * JAN[o]["re"] for o in OFS) / jre
    jef = sum(JAN[o]["ef"] * MILITARES[o] for o in OFS) / sum(MILITARES.values())
    sis = Counter(p["sis"] for p in ab).most_common()
    velhas = [p for p in abertas_em(FIM) if (FIM - p["ab"]).days > 30]
    eme = sorted([(o, p) for o in OFS for p in emerg(o)], key=lambda x: x[1][3])
    mot = Counter()
    for o in OFS:
        for k, v in motivos(o, INI, FIM).items():
            mot[k] += v[1]

    def li(t):
        return Paragraph(t, st("li", 9.5, leading=13.5, leftIndent=10, bulletIndent=0), bulletText="•")

    nv = len(s2(vencidos))
    lid = [x for x in sis if x[1] >= sis[1][1]]
    h = [
        Paragraph("Resumo do mês", H2),
        sp(1.5),
        li(
            f"<b>Panes:</b> {len(ab)} abertas e {len(re)} resolvidas, em {num(tm)} dias em média. O mês fechou com {len(abertas_em(FIM))} em aberto, {len(velhas)} delas há mais de 30 dias."
        ),
        li(
            f"<b>Sistemas:</b> {', '.join(f'{n} ({q})' for n, q in lid[:-1])} e {lid[-1][0]} ({lid[-1][1]}) somaram {pct(100 * sum(q for _, q in lid) / len(ab))} das panes abertas."
        ),
        li(
            f"<b>Emergências:</b> {pl(len(eme), 'pedido pendente', 'pedidos pendentes')}. O mais antigo espera há {espera(eme[0][1])} dias."
        ),
        li(
            f"<b>Controles:</b> {pl(nv, 'vencido', 'vencidos')}, {len(s2(vencer))} a vencer em 30 dias e {sum(EXECUTADOS.values())} executados no mês."
        ),
        li(
            f"<b>Efetivo:</b> {pct(efetivo(INI, FIM))} disponível, em média. O principal motivo de ausência foi {mot.most_common(1)[0][0].lower()}."
        ),
        sp(3),
        cartoes(
            [
                ("Panes abertas", str(len(ab)), f"janeiro: {jab}"),
                ("Panes resolvidas", str(len(re)), f"janeiro: {jre}"),
                ("Tempo de solução", f"{num(tm)} dias", f"janeiro: {num(jtm)} dias"),
                ("Emergências", str(len(eme)), f"pendentes; janeiro: {sum(len(emerg(o, fj)) for o in OFS)}"),
                ("Efetivo disponível", pct(efetivo(INI, FIM)), f"janeiro: {pct(jef)}"),
            ]
        ),
        sp(4),
        lado(
            [Paragraph("Panes por semana", H3), sp(1), graf_panes()],
            [Paragraph("Sistemas com mais panes abertas no mês", H3), sp(2), barras(sis[:6], META, passo=17, rot=98)],
        ),
        sp(4),
    ]
    c = (LARG - 58 * mm) / 6

    def linha(nome, jan, fev, tj, tf, fmt=str):
        return [nome] + [fmt(x) for x in (jan("ELT"), fev("ELT"), jan("ELE"), fev("ELE"), tj, tf)]

    def soma(nome, jan, fev):
        return linha(nome, jan, fev, sum(map(jan, OFS)), sum(map(fev, OFS)))

    def feitas(o):
        return len([p for p in PED[o] if p[2] and p[3] >= INI])

    linhas = [
        linha("Panes abertas", lambda o: JAN[o]["ab"], lambda o: len(novas(INI, FIM, o)), jab, len(ab)),
        linha("Panes resolvidas", lambda o: JAN[o]["re"], lambda o: len(resolvidas(INI, FIM, o)), jre, len(re)),
        linha(
            "Em aberto no fim do mês",
            lambda o: len(abertas_em(fj, o)),
            lambda o: len(abertas_em(FIM, o)),
            len(abertas_em(fj)),
            len(abertas_em(FIM)),
        ),
        linha(
            "Tempo médio de solução (dias)",
            lambda o: JAN[o]["tm"],
            lambda o: tempo(resolvidas(INI, FIM, o)),
            jtm,
            tm,
            num,
        ),
        soma("Pedidos de emergência feitos", lambda o: JAN[o]["eme"], feitas),
        soma("Controles executados", lambda o: JAN[o]["exe"], lambda o: EXECUTADOS[o]),
        linha(
            "Efetivo disponível", lambda o: JAN[o]["ef"], lambda o: efetivo(INI, FIM, (o,)), jef, efetivo(INI, FIM), pct
        ),
    ]
    h += [
        Paragraph("Por oficina, comparado ao mês anterior", H3),
        tabela(
            ["", "ELT jan.", "<b>ELT fev.</b>", "ELE jan.", "<b>ELE fev.</b>", "Total jan.", "<b>Total fev.</b>"],
            linhas,
            [58 * mm] + [c] * 6,
            direita=range(1, 7),
            negrito=(2, 4, 6),
            pad=2.2,
        ),
        sp(1),
        Paragraph(SO_UMA, NOTA),
        sp(4),
        Paragraph("Emergências de material pendentes", H3),
        tabela(
            ["Número", "Material", "Aeronave", "Oficina", "Pedido em", "Dias"],
            [[p[2], p[0], p[1], NOME[o], dt(p[3]), f'<font color="#b42318">{espera(p)}</font>'] for o, p in eme],
            [22 * mm, LARG - 121 * mm, 24 * mm, 32 * mm, 28 * mm, 15 * mm],
            direita=(5,),
            negrito=(5,),
            pad=2.2,
        ),
        sp(5),
        observacoes(
            "Onde preciso de apoio",
            "<i>Exemplo de texto, escrito por você:</i> cobrar a entrega do CMFD (9915) e do regulador de tensão (9914). As duas panes mais antigas dependem só desse material.",
        ),
    ]
    for of in OFS:
        r, nv = resolvidas(INI, FIM, of), novas(INI, FIM, of)
        feitos = [p for p in PED[of] if p[3] >= INI]
        at = [p for p in PED[of] if p[4]]
        ms = Counter(p["sis"] for p in nv)
        ano = Counter(JSIS[of]) + ms
        ls = []
        for n, k in sorted(ano.items(), key=lambda x: (-ms[x[0]], -x[1])):
            rs = [p for p in r if p["sis"] == n]
            ls.append(
                [
                    n,
                    str(ms[n]),
                    str(k),
                    f"{num(tempo(rs))} dias" if rs else "sem solução no mês",
                    str(len([p for p in abertas_em(FIM, of) if p["sis"] == n])),
                ]
            )
        mt = motivos(of, INI, FIM)
        e = emerg(of)
        c = (LARG - 56 * mm) / 4
        h += [
            PageBreak(),
            faixa(of),
            sp(1.5),
            cartoes(
                [
                    ("Panes abertas", str(len(nv)), f"janeiro: {JAN[of]['ab']}"),
                    ("Panes resolvidas", str(len(r)), f"janeiro: {JAN[of]['re']}"),
                    ("Tempo de solução", f"{num(tempo(r))} dias", f"janeiro: {num(JAN[of]['tm'])} dias"),
                    ("Emergências", str(len(e)), f"pendente há {max(map(espera, e))} dias"),
                    ("Controles vencidos", str(len(vencidos(of))), f"{len(vencer(of))} vencem em 30 dias"),
                ]
            ),
            sp(3.5),
            Paragraph("Sistemas que mais deram panes", H3),
            tabela(
                ["Sistema", "Abertas no mês", "Abertas no ano", "Tempo médio de solução", "Ainda em aberto"],
                ls,
                [56 * mm, c - 4 * mm, c - 4 * mm, c + 8 * mm, c],
                direita=(1, 2, 3, 4),
                negrito=(1,),
                pad=2.2,
            ),
            sp(3.5),
            Paragraph("Panes em aberto no fim do mês", H3),
            tab_panes(of, 2.2),
            sp(3.5),
            lado(
                [
                    Paragraph("Pedidos de material pendentes", H3),
                    tab_ped(of, 2.2),
                    sp(1),
                    Paragraph(
                        f"No mês: {pl(len(feitos), 'pedido feito', 'pedidos feitos')} e {pl(len(at), 'atendido', 'atendidos')}.",
                        NOTA,
                    ),
                ],
                [
                    Paragraph("Controles vencidos e a vencer em 30 dias", H3),
                    tab_venc(of, 2.2),
                    sp(1),
                    Paragraph(f"{EXECUTADOS[of]} controles executados no mês.", NOTA),
                ],
            ),
            sp(3.5),
            lado(
                [Paragraph("Panes por semana", H3), sp(1), graf_panes(of)],
                [
                    Paragraph("Disponibilidade do efetivo", H3),
                    Paragraph(
                        f"Em média, <b>{num(presentes(of, INI, FIM))} de {MILITARES[of]} militares</b> disponíveis por dia.",
                        T,
                    ),
                    sp(1.5),
                    tabela(
                        ["Motivo da ausência", "Militares", "Dias somados"],
                        [[k, str(v[0]), str(v[1])] for k, v in mt.items()],
                        [META - 46 * mm, 20 * mm, 26 * mm],
                        direita=(1, 2),
                        negrito=(2,),
                        pad=2.2,
                    ),
                    sp(1),
                    Paragraph(f"Já marcado para março: {previsto(of, d(1, 3), d(31, 3))}.", T),
                    Paragraph(SEG_SEX, NOTA),
                ],
            ),
            sp(3.5),
            observacoes(
                f"Observações da {NOME[of]}",
                {
                    "ELT": "<i>Exemplo de texto, escrito por você:</i> Comunicação lidera as panes pelo segundo mês, mas quase todas saíram em até três dias. O CMFD da 9915 é o caso que mais preocupa.",
                    "ELE": "<i>Exemplo de texto, escrito por você:</i> a 9914 tem a pane mais antiga e depende do regulador de tensão. A pane 027/ELT/27 está sendo pesquisada com a Eletrônica.",
                }[of],
            ),
        ]
    h += [sp(4), Paragraph("Elaborado por: [posto e nome do encarregado]", T)]
    documento(f"{SAIDA}/modelo_relatorio_mensal.pdf", "Relatório mensal de manutenção", "Fevereiro de 2027", h)


if __name__ == "__main__":
    semanal()
    mensal()
