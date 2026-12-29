"""Códigos de falha do FIM → manual de manutenção (app/modules/manuais/falhas.py).

Um FIM sintético com os quatro índices em tabela (com bordas, como no FIM real), o índice
geral da FRSEC e dois procedimentos; um AMM nas duas partes, AIPC, WM e um CMM com a pasta do
componente nomeada no TREE.xml. PDFs sintéticos (R-1).
"""

import json
from pathlib import Path

import fabrica_pdf as f
import pikepdf
import pytest

from app.modules.manuais import falhas, varredura
from scripts.manuais import varrer as comando

FIM = "FIM_9999"
CAP = f"{FIM}/040_FISEC_CHAPTER_34"
PROC_ADC = f"{CAP}/FIM9999_34-15-00-810-801-A-.PDF"
PROC_IND = f"{CAP}/FIM9999_34-56-00-810-803-A-.PDF"
# cadeia do FIM: procedimentos que não citam o AMM e remetem a outro procedimento
CADEIA = {
    "34-20-00-810-804-A": "FIM 34-15-00-810-801-A",  # um nível → o AMM do ADC
    "34-20-00-810-805-A": "FIM 34-20-00-810-806-A",  # dois níveis…
    "34-20-00-810-806-A": "FIM 34-56-00-810-803-A",  # …fora dos índices → AMM SDS
    "34-20-00-810-807-A": "FIM 34-20-00-810-808-A",  # laço sem AMM
    "34-20-00-810-808-A": "FIM 34-20-00-810-807-A",
}
MPP = "AMM_PART2_9999/CHAPTER_34/MPP9999_34-15-01-04-1.PDF"
MPP_TAREFA = "AMM_PART2_9999/CHAPTER_34/MPP9999_34-15-02-04-1.PDF"
SDS = "AMM_PART1_9999/CHAPTER_34/SDS9999_34-56-00.PDF"
AIPC = "AIPC_9999/CHAPTER_34/AIPC9999_34-15-00.PDF"
WM = "WM_9999/CHAPTER_34/WM9999_34-15-50-01.PDF"


def _tabela(caminho: Path, paginas: list[list[list[str]]]) -> None:
    """Um índice do FIM: em cada página, uma tabela com bordas (a 1ª linha é o cabeçalho)."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with pikepdf.new() as doc:
        for linhas in paginas:
            pagina = f.nova_pagina(doc, 612, 792)
            largura = 480 / len(linhas[0])
            comandos = "0.8 w\n"
            for i, linha in enumerate(linhas):
                for j, conteudo in enumerate(linha):
                    x, y = 60 + j * largura, 792 - (110 + i * 30)
                    comandos += f"{x:g} {y:g} {largura:g} 30 re S\n"
                    if conteudo:
                        comandos += f.texto(x + 4, y + 11, conteudo, 9)
            comandos += f.texto(60, 32, "MANUAL DE PESQUISA DE PANES", 8)  # fora da tabela
            f.desenhar(doc, pagina, comandos)
        doc.save(caminho)


def _procedimento(data: Path, rel: str, linhas: list[str], links: list[str]) -> None:
    """Um procedimento do FIM: texto com as referências e links GoToR para os destinos."""
    f.criar_pdf(
        data / rel,
        1,
        "Procedimento",
        links=[f.Link(0, f"link {i}", f.gotor(alvo)) for i, alvo in enumerate(links)],
        linhas=linhas,
    )


def _avionics(pdf: Path, quantos: int) -> list[str]:
    """Índice em que as células do código e da mensagem cobrem `quantos` procedimentos."""
    pdf.parent.mkdir(parents=True, exist_ok=True)
    cabecalho = ["CÓDIGO DE FALHA", "MENSAGEM CAS", "CÓDIGO DE FALHA (MM)", "PROCEDIMENTO"]
    procedimentos = [f"42-00-00-810-80{i + 1}-A" for i in range(quantos)]
    with pikepdf.new() as doc:
        pagina = f.nova_pagina(doc, 612, 792)
        comandos = "0.8 w\n" + "".join(
            f"{60 + j * 120} 682 120 30 re S\n" + f.texto(64 + j * 120, 693, nome, 9)
            for j, nome in enumerate(cabecalho)
        )
        for i, procedimento in enumerate(procedimentos):
            y = 652 - i * 30
            comandos += f"300 {y} 120 30 re S 420 {y} 120 30 re S\n"
            comandos += f.texto(304, y + 11, f"4200010{i}", 9) + f.texto(424, y + 11, procedimento, 9)
        # colunas mescladas: só as bordas dos lados, sem a de baixo
        fim = 682 - quantos * 30
        comandos += f"60 {fim} m 60 682 l S 180 {fim} m 180 682 l S\n"
        comandos += f.texto(64, 663, "42000100", 9) + f.texto(184, 663, "AVIONICS", 9)
        f.desenhar(doc, pagina, comandos)
        doc.save(pdf)
    return procedimentos


def test_celula_mesclada_que_continua_na_pagina_seguinte(tmp_path):
    """Sem a borda de baixo, a célula ainda vale, e para todas as linhas que ela cobre."""
    pdf = tmp_path / "660-FIM9999_CHAPTER42-FAULTCODE.PDF"
    procedimentos = _avionics(pdf, 3)
    campos = [linha.campos for linha in falhas.ler_lista(pdf, pdf.name)]
    assert [(c.get("codigo"), c.get("cas"), c["procedimento"]) for c in campos] == [
        ("42000100", "AVIONICS", procedimentos[0]),
        ("42000100", "AVIONICS", procedimentos[1]),
        ("42000100", "AVIONICS", procedimentos[2]),
    ]


def test_mensagem_que_cobre_varios_procedimentos_mostra_todos(abrir_telas, tmp_path):
    """AVIONICS leva a todos, cada um com as mensagens de manutenção que o indicam."""
    data = tmp_path / "data"
    capitulo = data / FIM / "040_FISEC_CHAPTER_42"
    procedimentos = _avionics(capitulo / "660-FIM9999_CHAPTER42-FAULTCODE.PDF", 4)
    _tabela(
        capitulo / "655-FIM9999_CHAPTER42-MAINLIST.PDF",
        [
            [
                ["CÓDIGO DE FALHA (MM)", "MENSAGEM DE MANUTENÇÃO", "PROCEDIMENTO"],
                ["42000101", "MDP 001", procedimentos[1]],
                ["42000102", "MDP 002", procedimentos[1]],
            ]
        ],
    )
    falhas.gravar(data, tmp_path / "index")
    [avionics] = [x for x in falhas.gerar(data)["falhas"] if x.get("mensagem") == "AVIONICS"]
    assert avionics["procedimentos"] == procedimentos
    assert "codigo_mm" not in avionics  # são quatro: nenhum é o da mensagem

    c = abrir_telas(data, tmp_path / "index")
    t = c.get("/manuais/busca", params={"q": "AVIONICS"}).text
    assert t.count('<details class="proc">') == 4 and "MDP 001, MDP 002" in t
    # o código (MM) de um deles leva à mensagem de manutenção, não à AVIONICS
    j = c.get("/manuais/api/falhas", params={"q": "42000101"}).json()
    assert [p["codigo"] for p in j["procedimentos"]] == [procedimentos[1]]


@pytest.fixture(scope="module")
def data(tmp_path_factory) -> Path:
    data = tmp_path_factory.mktemp("data-fim")
    # manuais de destino
    for rel, titulo in (
        (MPP, "MPP ADC remocao"),
        (MPP_TAREFA, "MPP ADC teste"),
        (SDS, "SDS indicador"),
        (AIPC, "AIPC ADC"),
        (WM, "WM ADC"),
    ):
        f.criar_pdf(data / rel, 1, titulo)
    cmm = data / "CMM_X"
    f.criar_pdf(cmm / "CMM_1702" / "020_CMM" / "CMM1702_00000.PDF", 1, "CMM painel")
    (cmm / "ADM_CMM_X_TREE.xml").write_text(
        '<CMM><folder label="CMM_1702" desc="CMM-1702 (24-31-06) - Painel Eletrico"/></CMM>',
        "utf-8",
    )

    # índices do capítulo 34
    _tabela(
        data / CAP / "655-FIM9999_CHAPTER34-MAINLIST.PDF",
        [
            [
                ["CÓDIGO DE FALHA (MM)", "MENSAGEM DE MANUTENÇÃO", "PROCEDIMENTO"],
                ["34120200", "ADC 001", "34-15-00-810-801-A"],
                ["34120300", "P_PITOT 002", "34-15-00-810-801-A"],
            ],
            [  # a tabela continua na página seguinte, com o cabeçalho repetido
                ["CÓDIGO DE FALHA (MM)", "MENSAGEM DE MANUTENÇÃO", "PROCEDIMENTO"],
                ["34120400", "ADC 002", "34-99-00-810-801-A"],  # procedimento sem PDF
                ["34120500", "SPD 001", "34-20-00-810-804-A"],
                ["34120600", "SPD 002", "34-20-00-810-805-A"],
                ["34120700", "SPD 003", "34-20-00-810-807-A"],
            ],
        ],
    )
    _tabela(
        data / CAP / "660-FIM9999_CHAPTER34-FAULTCODE.PDF",
        [
            [
                ["CÓDIGO DE FALHA", "MENSAGEM CAS", "CÓDIGO DE FALHA (MM)", "PROCEDIMENTO"],
                ["34400000", "STORM (CAUTION)", "", ""],
                ["34550100", "", "", "34-56-00-810-803-A"],
            ]
        ],
    )
    _tabela(
        data / CAP / "610-FIM9999_CHAPTER34-CASLIST.PDF",
        [
            [
                ["MENSAGEM CAS", "TIPO", "DESCRIÇÃO", "CÓDIGO DE FALHA"],
                ["STORM", "CAUTION", "Tempestade proxima", "34400000"],
            ]
        ],
    )
    _tabela(
        data / CAP / "620-FIM9999_CHAPTER34-OBSLIST.PDF",
        [[["DESCRIÇÃ0 DA FALHA", "CÓDIGO DE FALHA"], ["Indicador apagado", "34550100"]]],
    )
    # índice geral (FRSEC): a mesma mensagem, sem o código numérico
    _tabela(
        data / FIM / "030_FRSEC" / "655-FIM9999_FRSEC-MAINLIST.PDF",
        [[["MENSAGEM DE MANUTENÇÃO", "PROCEDIMENTO"], ["ADC 001", "34-15-00-810-801-A"]]],
    )

    # procedimentos
    _procedimento(
        data,
        PROC_ADC,
        [
            "TAREFA 34-15-00-810-801",
            "(1) Falha no ADC (AMM MPP 34-15-01/401 e AIPC 34-15-00).",
            "(2) Cablagem (WM 34-15-50). Teste (AMM 34-15-02-720-801-A/500).",
            "(3) Painel (CMM 24-31-06). Componente (CMM 99-99-99).",
        ],
        [
            "../../AMM_PART2_9999/CHAPTER_34/MPP9999_34-15-01-04-1.PDF",
            "../../" + AIPC,
            "../../" + WM,
        ],
    )
    _procedimento(data, PROC_IND, ["Indicador (AMM SDS 34-56-00/1)."], [])  # sem link: pelo nome
    for proc, destino in CADEIA.items():
        _procedimento(
            data, f"{CAP}/FIM9999_{proc}-.PDF", [f"Execute o procedimento ({destino})."], []
        )
    return data


@pytest.fixture(scope="module")
def conteudo(data):
    return falhas.gerar(data)


def _falha(conteudo, **campos):
    achadas = [x for x in conteudo["falhas"] if all(x.get(k) == v for k, v in campos.items())]
    assert len(achadas) == 1, (campos, achadas)
    return achadas[0]


def test_mensagem_de_manutencao_leva_ao_procedimento_e_ao_amm(conteudo):
    adc = _falha(conteudo, mensagem="ADC 001")
    assert adc["tipo"] == "manutencao" and adc["codigo"] == "34120200" and adc["capitulo"] == "34"
    assert adc["procedimentos"] == ["34-15-00-810-801-A"]
    # a do capítulo e a do índice geral viram uma entrada só, com as duas origens
    assert {i["documento"].rsplit("/", 1)[-1] for i in adc["indices"]} == {
        "655-FIM9999_CHAPTER34-MAINLIST.PDF",
        "655-FIM9999_FRSEC-MAINLIST.PDF",
    }
    assert [(m["manual"], m["ref"], m["documento"]) for m in adc["manutencao"]] == [
        ("AMM MPP", "34-15-01/401", MPP),  # pelo link do procedimento
        ("AMM", "34-15-02-720-801-A/500", MPP_TAREFA),  # tarefa citada sem link: pelo nome
    ]
    assert adc["manutencao"][0]["papel"] == "tarefa de manutenção"


def test_sublinhado_e_paginas_seguintes(conteudo):
    assert _falha(conteudo, mensagem="P_PITOT 002")["codigo"] == "34120300"
    adc2 = _falha(conteudo, mensagem="ADC 002")  # na 2ª página do índice
    assert adc2["procedimentos"] == ["34-99-00-810-801-A"] and adc2["manutencao"] == []
    assert adc2["indices"][0]["pagina"] == 2


def test_cas_e_falha_observada_pelo_codigo(conteudo):
    cas = _falha(conteudo, tipo="cas", mensagem="STORM")
    assert cas["nivel"] == "CAUTION" and cas["descricao"] == "Tempestade proxima"
    assert cas["codigo"] == "34400000" and cas["procedimentos"] == []  # o FIM não tem
    obs = _falha(conteudo, tipo="observada", descricao="Indicador apagado")
    assert obs["procedimentos"] == ["34-56-00-810-803-A"]  # pelo índice de códigos
    assert [(m["manual"], m["documento"]) for m in obs["manutencao"]] == [("AMM SDS", SDS)]


def test_referencias_do_procedimento(conteudo):
    proc = conteudo["procedimentos"]["34-15-00-810-801-A"]
    assert proc["documento"] == PROC_ADC
    refs = {(r["manual"], r["ref"]): r for r in proc["referencias"]}
    assert refs[("AIPC", "34-15-00")]["documento"] == AIPC
    assert refs[("WM", "34-15-50")]["documento"] == WM
    assert refs[("WM", "34-15-50")]["papel"] == "diagrama elétrico"
    cmm = refs[("CMM", "24-31-06")]  # pela pasta do componente no TREE.xml
    assert cmm["documento"] is None and cmm["pasta"] == "CMM_X/CMM_1702"
    assert cmm["titulo"] == "CMM-1702 (24-31-06) - Painel Eletrico"
    assert refs[("CMM", "99-99-99")]["documento"] is None  # citado, fora do acervo
    assert ("FIM", "34-15-00-810-801") not in refs  # o próprio procedimento não conta


def test_resumo(conteudo):
    r = conteudo["resumo"]
    assert r["por_tipo"] == {"manutencao": 6, "codigo": 2, "cas": 1, "observada": 1}
    assert r["falhas_com_amm_indireto"] == 2  # SPD 001 e SPD 002
    assert r["falhas_sem_amm"] == 2  # SPD 003 (laço) e ADC 002 (procedimento sem PDF)
    assert r["procedimentos_sem_pdf"] == ["34-99-00-810-801-A"]
    assert r["falhas_sem_procedimento"] == 2  # STORM, nas listas CAS e de códigos
    assert r["referencias_sem_documento"] == ["CMM 99-99-99"]
    assert conteudo["formato"] == "manuais-a29/codigos-de-falha"
    assert conteudo["fontes"][0]["manual"] == FIM


def test_comando_grava_o_json_no_indice(data, tmp_path, capsys):
    index = tmp_path / "index"
    comando.main(["--acervo", str(data), "--indice", str(index)])
    assert "Códigos de falha: 10, em 6 procedimentos" in capsys.readouterr().out
    gravado = json.loads((index / falhas.ARQUIVO).read_text("utf-8"))
    assert gravado["resumo"]["falhas"] == 10
    assert not list(index.glob("*.tmp"))  # gravação atômica


def test_acervo_sem_fim_nao_gera_codigos(tmp_path):
    (tmp_path / "data").mkdir()
    assert falhas.gravar(tmp_path / "data", tmp_path / "i")[1]["fontes"] == []


# ----------------------------------------------------------------------------- consulta


def test_cas_com_o_nivel_colado_vira_uma_entrada_so(conteudo):
    # "STORM (CAUTION)" no índice de códigos: a mensagem sem o nível, o nível no campo
    cod = _falha(conteudo, tipo="codigo", codigo="34400000")
    assert cod["mensagem"] == "STORM" and cod["nivel"] == "CAUTION"
    assert falhas._mensagem_cas("STORM C", "CAUTION") == ("STORM", "CAUTION")
    assert falhas._mensagem_cas("WING CLOS A", "ADVISORY") == ("WING CLOS", "ADVISORY")
    assert falhas._mensagem_cas("ARM OFF", "CAUTION") == ("ARM OFF", "CAUTION")  # nada a tirar


@pytest.mark.parametrize(
    "texto, chaves",
    [
        ("ADC 001", {"ADC001", "ADC1"}),
        ("adc001", {"ADC001", "ADC1"}),
        ("adc_001", {"ADC001", "ADC1"}),
        ("MDP1 038", {"MDP1038", "MDP138"}),
        ("34-15-00-810-801-A", {"341500810801A"}),
        ("  ", set()),
    ],
)
def test_chaves_de_procura(texto, chaves):
    assert falhas.chaves(texto) == chaves


@pytest.fixture(scope="module")
def ix(conteudo):
    return falhas.IndiceDeFalhas(conteudo)


@pytest.mark.parametrize("q", ["ADC 001", "adc001", "adc 1", "ADC_001", "34120200"])
def test_procura_em_qualquer_grafia(ix, q):
    achados = ix.procurar(q)
    assert [a.falha["mensagem"] for a in achados] == ["ADC 001"]
    proc = achados[0].procedimentos[0]
    assert proc["codigo"] == "34-15-00-810-801-A" and proc["url"] == "/manuais/doc/" + PROC_ADC
    # o AMM primeiro; o CMM achado pela pasta leva à página do componente
    assert [r["manual"] for r in proc["referencias"]][:2] == ["AMM MPP", "AMM"]
    assert proc["referencias"][0]["url"] == "/manuais/doc/" + MPP
    cmm = next(r for r in proc["referencias"] if r["ref"] == "24-31-06")
    assert cmm["url"] == "/manuais/manual/CMM_X/CMM_1702"
    assert next(r for r in proc["referencias"] if r["ref"] == "99-99-99")["url"] is None


def test_cas_e_codigo_da_mesma_falha_aparecem_juntos(ix, conteudo):
    achados = ix.procurar("storm")
    assert len(achados) == 1 and achados[0].falha["tipo"] == "cas"
    assert achados[0].falha["descricao"] == "Tempestade proxima"
    antes = json.dumps(conteudo["falhas"], sort_keys=True)
    ix.procurar("34400000")
    assert json.dumps(conteudo["falhas"], sort_keys=True) == antes  # juntar não altera o índice


def test_procura_pelo_procedimento_e_sugestoes(ix):
    achados = ix.procurar("34-15-00-810-801-A")
    assert achados[0].falha["tipo"] == "procedimento"
    assert {f["mensagem"] for f in achados[0].falha["falhas"]} == {"ADC 001", "P_PITOT 002"}
    assert ix.procurar("XYZ 999") == [] and ix.procurar("") == []
    assert ix.sugerir("adc") == ["ADC 001", "ADC 002"]
    assert ix.sugerir("p_pit") == ["P_PITOT 002"]
    assert ix.sugerir("a") == []  # uma letra só: não sugere


# ----------------------------------------------------------------------------- atualização


def test_refaz_o_indice_so_quando_o_fim_muda(data, tmp_path):
    index = tmp_path / "index"
    assert falhas.precisa_gerar(data, index)  # não existe
    assert falhas.atualizar_se_preciso(data, index) is True
    assert not falhas.precisa_gerar(data, index)
    assert falhas.atualizar_se_preciso(data, index) is False  # nada mudou
    # um PDF do FIM com outra data (revisão nova, troca pela mídia): refaz
    import os

    alvo = data / PROC_IND
    st = alvo.stat()
    try:
        os.utime(alvo, (st.st_atime, st.st_mtime + 3600))
        assert falhas.precisa_gerar(data, index)
    finally:
        os.utime(alvo, (st.st_atime, st.st_mtime))
    sem_fim = tmp_path / "sem-fim"
    sem_fim.mkdir()
    assert not falhas.precisa_gerar(sem_fim, index)


def test_amm_indireto_pela_cadeia_do_fim(conteudo):
    """backlog/codigos-de-falha §2: procedimento sem AMM que remete a outro do FIM."""
    procs = conteudo["procedimentos"]
    um = procs["34-20-00-810-804-A"]["indiretas"]
    assert {(r["manual"], r["ref"]) for r in um} == {
        ("AMM MPP", "34-15-01/401"),
        ("AMM", "34-15-02-720-801-A/500"),
    }
    assert all(r["via"] == ["34-15-00-810-801-A"] for r in um)
    assert next(r for r in um if r["manual"] == "AMM MPP")["documento"] == MPP
    dois = procs["34-20-00-810-805-A"]["indiretas"]
    assert [(r["manual"], r["ref"], r["via"]) for r in dois] == [
        ("AMM SDS", "34-56-00/1", ["34-20-00-810-806-A", "34-56-00-810-803-A"])
    ]
    assert dois[0]["documento"] == SDS
    assert "indiretas" not in procs["34-20-00-810-807-A"]  # laço: termina, sem AMM
    assert "indiretas" not in procs["34-15-00-810-801-A"]  # quem cita o AMM não ganha indireto
    assert "34-20-00-810-806-A" not in procs  # lido só para a cadeia
    adc3 = _falha(conteudo, mensagem="SPD 001")
    assert {r["ref"] for r in adc3["manutencao"]} == {"34-15-01/401", "34-15-02-720-801-A/500"}
    assert _falha(conteudo, mensagem="SPD 003")["manutencao"] == []


# ----------------------------------------------------------------------------- telas


@pytest.fixture(scope="module")
def indice_falhas(data, tmp_path_factory):
    index = tmp_path_factory.mktemp("index-falhas")
    falhas.gravar(data, index)
    return index


@pytest.fixture()
def cli_falhas(abrir_telas, data, indice_falhas):
    return abrir_telas(data, indice_falhas)


def test_busca_mostra_o_codigo_de_falha(cli_falhas):
    t = cli_falhas.get("/manuais/busca", params={"q": "adc1"}).text
    assert 'id="falhas"' in t and "ADC 001" in t and "Mensagem de manutenção" in t
    assert f'href="/manuais/doc/{PROC_ADC}"' in t  # o procedimento do FIM
    assert f'href="/manuais/doc/{MPP}"' in t  # a tarefa do AMM
    assert 'href="/manuais/manual/CMM_X/CMM_1702"' in t
    assert "citado pelo FIM, não está no acervo" in t  # o CMM 99-99-99
    assert 'id="sem-resultado"' not in t  # achou a falha: não diz "nada encontrado"


def test_busca_cas_sem_procedimento_e_sugestoes(cli_falhas):
    t = cli_falhas.get("/manuais/busca", params={"q": "STORM"}).text
    assert "O FIM não traz procedimento para esta mensagem." in t and "CAUTION" in t
    t = cli_falhas.get("/manuais/busca", params={"q": "adc"}).text
    assert 'id="falhas"' not in t and 'id="sugestoes-falha"' in t
    assert 'href="/manuais/busca?q=ADC%20001"' in t


def test_api_busca_com_falhas(cli_falhas):
    j = cli_falhas.get("/manuais/api/busca", params={"q": "ADC 001"}).json()
    assert [f["mensagem"] for f in j["falhas"]] == ["ADC 001"]
    assert j["falhas"][0]["procedimentos"][0]["referencias"][0]["documento"] == MPP
    assert cli_falhas.get("/manuais/api/busca", params={"q": "adc"}).json()["sugestoes_falha"] == [
        "ADC 001",
        "ADC 002",
    ]


def test_sugestoes_ao_digitar_trazem_as_mensagens_de_falha(cli_falhas):
    itens = cli_falhas.get("/manuais/api/sugestoes", params={"q": "adc"}).json()["itens"]
    assert [i["rotulo"] for i in itens if i["tipo"] == "falha"] == ["ADC 001", "ADC 002"]
    assert itens[0]["url"] == "/manuais/busca?q=ADC%20001"


def test_busca_mostra_o_amm_indireto(cli_falhas):
    html = cli_falhas.get("/manuais/busca", params={"q": "SPD 002"}).text
    assert "não cita o AMM; o procedimento do FIM a que ele remete cita" in html
    assert "indireto, via FIM 34-20-00-810-806-A → 34-56-00-810-803-A" in html
    assert "/manuais/doc/" + SDS in html
    html = cli_falhas.get("/manuais/busca", params={"q": "SPD 003"}).text
    assert "Este procedimento não cita o AMM." in html


def test_sem_o_indice_de_falhas_a_busca_segue(abrir_telas, data, tmp_path):
    c = abrir_telas(data, tmp_path / "index")
    r = c.get("/manuais/busca", params={"q": "ADC 001"})
    assert r.status_code == 200 and 'id="falhas"' not in r.text
    j = c.get("/manuais/api/busca", params={"q": "ADC 001"}).json()
    assert j["falhas"] == [] and j["sugestoes_falha"] == []


# --------------------------------------------------------------- consulta da tela da pane


def _fim(cliente, **params):
    r = cliente.get("/manuais/api/falhas", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def test_pane_chega_ao_procedimento_pela_mensagem(cli_falhas):
    j = _fim(cli_falhas, q="adc 1")
    [proc] = j["procedimentos"]
    assert proc["codigo"] == "34-15-00-810-801-A"
    assert proc["url"] == f"/manuais/doc/{PROC_ADC}"
    assert proc["mensagens"] == ["ADC 001", "P_PITOT 002"]
    j = _fim(cli_falhas, q="adc")
    assert j["procedimentos"] == [] and j["sugestoes"] == ["ADC 001", "ADC 002"]


def test_pane_lista_todos_os_procedimentos_do_ata(cli_falhas):
    j = _fim(cli_falhas, ata="34")
    codigos = [p["codigo"] for p in j["procedimentos"]]
    assert codigos == sorted(codigos) and "34-15-00-810-801-A" in codigos
    [sem_pdf] = [p for p in j["procedimentos"] if p["codigo"] == "34-99-00-810-801-A"]
    assert sem_pdf["url"] is None
    assert _fim(cli_falhas, ata="99")["procedimentos"] == []
    assert cli_falhas.get("/manuais/api/falhas", params={"ata": "3"}).status_code == 422


def test_pane_avisa_quando_os_codigos_ainda_nao_foram_lidos(abrir_telas, data, tmp_path):
    c = abrir_telas(data, tmp_path / "index")
    assert _fim(c, ata="34") == {"disponivel": False, "procedimentos": [], "sugestoes": []}


# ------------------------------------------------------------ manuais do sistema da pane


@pytest.fixture(scope="module")
def indice_catalogado(data, tmp_path_factory):
    index = tmp_path_factory.mktemp("index-catalogado")
    varredura.varrer(data, index)
    falhas.gravar(data, index)
    return index


@pytest.fixture()
def cli_catalogo(abrir_telas, data, indice_catalogado):
    return abrir_telas(data, indice_catalogado)


def test_publicacoes_do_ata_leva_ao_capitulo_de_cada_manual(cli_catalogo):
    j = cli_catalogo.get("/manuais/api/publicacoes", params={"ata": "34"}).json()
    por_url = {m["url"]: m for m in j}
    assert {f"/manuais/manual/{CAP}", "/manuais/manual/AIPC_9999/CHAPTER_34", "/manuais/manual/WM_9999/CHAPTER_34"} <= set(por_url)
    assert len(por_url) == len(j) and all(m["documentos"] > 0 and m["descricao"] for m in j)
    assert por_url[f"/manuais/manual/{CAP}"]["sigla"] == "FIM"
    for m in j:
        assert cli_catalogo.get(m["url"]).status_code == 200, m


def test_publicacoes_do_ata_sem_capitulo_ou_codigo_invalido(cli_catalogo):
    assert cli_catalogo.get("/manuais/api/publicacoes", params={"ata": "99"}).json() == []
    for errado in ("3", "3%", "ab", ""):
        assert cli_catalogo.get("/manuais/api/publicacoes", params={"ata": errado}).status_code == 422
