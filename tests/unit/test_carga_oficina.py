"""Carga inicial de uma oficina pelas planilhas de docs/modelos_carga (scripts/oficinas/carga.py)."""

import sqlite3
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from openpyxl import Workbook
from sqlalchemy import func, select, update

from app.bootstrap import config, database
from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario, UsuarioOficina
from app.modules.encarregado import service as encarregado
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.oficinas.models import Oficina
from app.modules.panes.models import Pane, SistemaAta
from app.modules.vencimentos.models import ControleVencimento, ExecucaoVencimentoHistorico, TipoControle
from app.shared.core.enums import CategoriaCiencia
from app.shared.core.tempo import hoje_local, para_local
from scripts.oficinas import carga as comando
from scripts.oficinas.gravacao_carga import carregar
from scripts.oficinas.planilhas_carga import ABAS_INVENTARIO, ABAS_PANES, CargaError, ler

RAIZ = Path(__file__).resolve().parents[2]
HOJE = hoje_local()

INVENTARIO = {
    "EQUIPAMENTOS": [["BAT-100-01", "BATERIA", "Bateria principal"], ["GER-7", "GERADOR", None]],
    "POSIÇÕES": [
        ["BATERIA 1", "BAT-100-01", "CEI", "EL1", None], ["BATERIA 2", "BAT-100-01", "CEI", "EL2", "Reserva"],
        ["GERADOR", "GER-7", "CES", "GE", None],
    ],
    "INVENTÁRIO": [
        ["5902", "BATERIA 1", "BAT-100-01", "SN-1", datetime(2025, 3, 10), None],
        ["5902", "BATERIA 2", "BAT-100-01", "SN-2", None, "trocar a etiqueta"],
        ["5902", "GERADOR", "GER-7", "G-1", None, None], ["ESTOQUE", None, "BAT-100-01", "SN-3", None, None],
    ],
    "TIPOS": [["CAP", "Teste de capacidade", 45], ["TBO", "Time Between Overhaul", 30], ["SEMUSO", "Outro", 10]],
    "CONTROLES": [
        ["BAT-100-01", "SN-1", "CAP", "MESES", 12, datetime.combine(HOJE - timedelta(days=30), datetime.min.time()), "ABC", None],
        ["BAT-100-01", "SN-2", "CAP", "MESES", 12, datetime(2020, 5, 4), None, "sem etiqueta"],
        ["BAT-100-01", "SN-3", "CAP", "MESES", 12, datetime.combine(HOJE, datetime.min.time()), None, None],
        ["GER-7", "G-1", "TBO", "HORAS DE VOO", 1200, datetime(2025, 1, 1), None, None],
    ],
    "EFETIVO": [["Fulano de Tal"]],
}
PANES = [
    ["5905", "33 - Sistema de Iluminação", "Farol apagado", datetime(2025, 2, 1), datetime(2025, 2, 3), "Lâmpada trocada", "XYZ", None],
    ["5902", "24 - Sistema Elétrico", "Gerador sem tensão", datetime(2024, 12, 30), datetime(2025, 1, 4), "Regulador trocado", "ABC", "data aproximada"],
    ["5902", "NÃO INFORMADO", "Tomada solta", datetime(2024, 3, 5), datetime(2024, 3, 5), None, None, None],
    ["5902", "24 - Sistema Elétrico", "Bateria fraca", datetime(2025, 1, 10), datetime(2025, 1, 11), "Carregada", None, None],
]


def _planilha(arquivo: Path, abas: dict[str, list], oficina: str = "ELE") -> Path:
    """No formato dos modelos: título, contagem, cabeçalho na linha 3, exemplo na 4 e dados a partir da 5."""
    campos = ABAS_PANES if "PANES" in abas else ABAS_INVENTARIO
    livro = Workbook()
    livro.active.title = "LEIA-ME"
    livro["LEIA-ME"].append(["Modelo para o SAA29"])
    livro["LEIA-ME"].append(["Oficina (sigla)", oficina])
    for aba, colunas in campos.items():
        folha = livro.create_sheet(aba)
        folha["A1"], folha["A2"] = aba, "Linhas prontas: 0"
        titulos = [c.titulo + (" *" if c.obrigatorio else "") for c in colunas.values()]
        for i, titulo in enumerate([*titulos, "Situação"], 1):
            folha.cell(3, i, titulo)
        folha.cell(4, 1, "PN-EXEMPLO-01")
        folha.cell(4, len(titulos) + 1, "EXEMPLO (não é carregado)")
        for n, linha in enumerate(abas.get(aba, []), 5):
            for i, valor in enumerate(linha, 1):
                folha.cell(n, i, valor)
    livro.save(arquivo)
    return arquivo


def _com(aba: str, linha: int, **mudancas) -> dict[str, list]:
    """O inventário certo com algumas células trocadas."""
    colunas = list(ABAS_INVENTARIO[aba])
    copia = {nome: [list(valores) for valores in linhas] for nome, linhas in INVENTARIO.items()}
    for campo, valor in mudancas.items():
        copia[aba][linha - 5][colunas.index(campo)] = valor
    return copia


@pytest.fixture
def planilhas(tmp_path):
    def _ler(inventario=None, panes=None, oficina="ELE"):
        arquivos = []
        if inventario:
            arquivos.append(_planilha(tmp_path / "inventario.xlsx", inventario, oficina))
        if panes:
            arquivos.append(_planilha(tmp_path / "panes.xlsx", {"PANES": panes}, oficina))
        return [ler(a) for a in arquivos]
    return _ler


@pytest.fixture
async def autor(db, criar_conta) -> Usuario:
    """Quem faz a carga, e as duas aeronaves das planilhas."""
    for matricula, serie in (("5902", "S-5902"), ("5905", "S-5905")):
        if await db.scalar(select(Aeronave.id).where(Aeronave.matricula == matricula)) is None:
            db.add(Aeronave(matricula=matricula, serial_number=serie, modelo="A-29B"))
    for codigo, descricao in (("24", "SISTEMA ELÉTRICO"), ("33", "SISTEMA DE ILUMINAÇÃO")):
        if await db.scalar(select(SistemaAta.id).where(SistemaAta.codigo == codigo)) is None:
            db.add(SistemaAta(codigo=codigo, descricao=descricao))
    return (await criar_conta("ADMINISTRADOR"))["usuario"]


# ---- Leitura ----

def test_planilha_certa_e_lida_sem_o_exemplo(planilhas):
    (p,) = planilhas(INVENTARIO)
    assert not p.erros and p.oficina == "ELE"
    assert [e.pn for e in p.abas["EQUIPAMENTOS"]] == ["BAT-100-01", "GER-7"]
    assert p.abas["INVENTÁRIO"][0].linha == 5 and p.abas["INVENTÁRIO"][0].instalacao == date(2025, 3, 10)


@pytest.mark.parametrize("aba, linha, mudancas, mensagem", [
    ("EQUIPAMENTOS", 6, {"pn": "BAT-100-01"}, "P/N repetido, igual à linha 5"),
    ("EQUIPAMENTOS", 5, {"nome": "  "}, "falta preencher Nome do equipamento"),
    ("EQUIPAMENTOS", 6, {"nome": "x" * 101}, "passa de 100 caracteres"),
    ("POSIÇÕES", 6, {"nome": "bateria 1"}, "nome de posição repetido"),
    ("POSIÇÕES", 7, {"pn": "OUTRO"}, "o P/N OUTRO não está em EQUIPAMENTOS"),
    ("POSIÇÕES", 7, {"siloms": None}, "falta preencher Posição no SILOMS"),
    ("INVENTÁRIO", 6, {"sn": "sn-1"}, "S/N repetido"),
    ("INVENTÁRIO", 6, {"posicao": "BATERIA 1"}, "posição ocupada duas vezes"),
    ("INVENTÁRIO", 6, {"posicao": None}, "falta a posição"),
    ("INVENTÁRIO", 6, {"posicao": "ASA"}, "a posição ASA não está em POSIÇÕES"),
    ("INVENTÁRIO", 7, {"posicao": "BATERIA 1"}, "a posição BATERIA 1 é do P/N BAT-100-01"),
    ("INVENTÁRIO", 8, {"posicao": "GERADOR"}, "item em ESTOQUE não tem posição"),
    ("INVENTÁRIO", 5, {"sn": datetime(2025, 10, 3)}, "o Excel trocou S/N por uma data"),
    ("INVENTÁRIO", 5, {"sn": "#N/A"}, "tem um erro do Excel"),
    ("INVENTÁRIO", 5, {"instalacao": "ontem"}, "não é uma data"),
    ("TIPOS", 5, {"aviso": 400}, "o aviso vai até 365 dias"),
    ("TIPOS", 5, {"aviso": "um mês"}, "precisa ser um número inteiro"),
    ("CONTROLES", 5, {"sn": "SN-9"}, "não está em INVENTÁRIO"),
    ("CONTROLES", 5, {"tipo": "XYZ"}, "o tipo XYZ não está em TIPOS"),
    ("CONTROLES", 5, {"conta": "DIAS"}, "escolha MESES ou HORAS DE VOO"),
    ("CONTROLES", 5, {"intervalo": 0}, "entre 1 e 600 meses"),
    ("CONTROLES", 5, {"intervalo": 1.5}, "precisa ser um número inteiro"),
    ("CONTROLES", 6, {"intervalo": 24}, "intervalo de 24 meses, e a linha 5 usa 12"),
    ("CONTROLES", 5, {"execucao": None}, "falta preencher Data da última execução"),
    ("CONTROLES", 5, {"execucao": datetime(2199, 1, 1)}, "está no futuro"),
    ("CONTROLES", 5, {"execucao": datetime(1925, 1, 1)}, "é anterior a 2000"),
    ("CONTROLES", 6, {"sn": "SN-1"}, "controle repetido"),
])
def test_erro_diz_a_aba_e_a_linha(planilhas, aba, linha, mudancas, mensagem):
    (p,) = planilhas(_com(aba, linha, **mudancas))
    assert any(e.startswith(f"{aba}, linha {linha}: ") and mensagem in e for e in p.erros), p.erros


@pytest.mark.parametrize("valor, dia", [("10/03/2025", date(2025, 3, 10)), (45726, date(2025, 3, 10))])
def test_data_colada_como_texto_ou_numero_vale(planilhas, valor, dia):
    (p,) = planilhas(_com("INVENTÁRIO", 5, instalacao=valor))
    assert not p.erros and p.abas["INVENTÁRIO"][0].instalacao == dia


def test_sn_que_veio_como_numero_e_avisado(planilhas):
    (p,) = planilhas(_com("INVENTÁRIO", 8, sn=123) | {"CONTROLES": INVENTARIO["CONTROLES"][:2]})
    assert not p.erros and p.abas["INVENTÁRIO"][3].sn == "123"
    assert any("Confira os zeros à esquerda" in a for a in p.avisos)


def test_panes_com_data_trocada_ou_repetidas(planilhas):
    trocada = [*PANES[0][:3], datetime(2025, 2, 5), datetime(2025, 2, 3), *PANES[0][5:]]
    (p,) = planilhas(panes=[trocada, PANES[1], PANES[1]])
    assert [e.split(": ", 1)[1] for e in p.erros] == [
        "a conclusão é anterior à abertura.", "pane repetida, igual à linha 6.",
    ]


def test_dados_na_linha_do_exemplo_nao_somem_calados(tmp_path):
    arquivo = _planilha(tmp_path / "p.xlsx", {"PANES": PANES})
    from openpyxl import load_workbook
    livro = load_workbook(arquivo)
    for i, valor in enumerate(PANES[0], 1):
        livro["PANES"].cell(4, i, valor)
    livro.save(arquivo)
    assert "linha cinza do exemplo" in ler(arquivo).erros[0]


def test_arquivo_que_nao_e_o_modelo_e_recusado(tmp_path):
    outro = tmp_path / "outro.xlsx"
    Workbook().save(outro)
    (tmp_path / "texto.xlsx").write_text("oi", encoding="utf-8")
    for nome, mensagem in (("outro.xlsx", "não é um dos modelos"), ("texto.xlsx", "não é uma planilha"), ("nada.xlsx", "não encontrado")):
        with pytest.raises(CargaError, match=mensagem):
            ler(tmp_path / nome)
    sem_oficina = _planilha(tmp_path / "s.xlsx", {"PANES": PANES}, oficina="")
    with pytest.raises(CargaError, match="falta a sigla da oficina"):
        ler(sem_oficina)


@pytest.mark.parametrize("nome", ["modelo_inventario_controles.xlsx", "modelo_panes_antigas.xlsx"])
def test_o_programa_entende_os_modelos_vazios(nome):
    """Os modelos não vão para o Git (*.xlsx): só há o que conferir no computador que os tem."""
    arquivo = RAIZ / "docs" / "modelos_carga" / nome
    if not arquivo.is_file():
        pytest.skip("modelo não está neste computador")
    p = ler(arquivo)
    assert not p.erros and p.oficina == "ELE"
    assert {aba: len(linhas) for aba, linhas in p.abas.items() if linhas} in ({}, {"TIPOS": 5})


# ---- Inventário e controles ----

async def test_carga_do_inventario_com_a_oficina_inativa(db, planilhas, autor):
    r = await carregar(db, planilhas(INVENTARIO), autor)
    assert not r.erros and not r.ativa
    assert r.novos == Counter({
        "P/N": 2, "tipos de controle": 1, "controles por P/N": 1, "posições": 3, "S/N": 4, "instalações": 3, "execuções": 3})
    assert {k: v for k, v in r.na_planilha.items() if v} == {
        "controles por horas de voo": 1, "observações de S/N": 1, "pessoas do efetivo": 1}
    assert r.situacoes == Counter({"OK": 2, "VENCIDO": 1})
    assert r.vencidos == ["BAT-100-01, S/N SN-2: CAP venceu em 04/05/2021"]
    assert await db.scalar(select(func.count()).select_from(TipoControle).where(TipoControle.nome == "SEMUSO")) == 0

    controle = await db.scalar(
        select(ControleVencimento).join(ItemEquipamento).where(ItemEquipamento.numero_serie == "SN-1"))
    ultima = HOJE - timedelta(days=30)
    assert controle.data_ultima_exec == ultima and controle.data_vencimento == ultima.replace(year=ultima.year + 1)
    observacoes = set(await db.scalars(select(ExecucaoVencimentoHistorico.observacao)))
    assert observacoes == {"Carga inicial. Executado por ABC.", "Carga inicial. sem etiqueta", "Carga inicial."}

    instalacoes = (await db.scalars(select(Instalacao))).all()
    assert {i.data_instalacao for i in instalacoes} == {date(2025, 3, 10), HOJE}
    assert all(i.usuario_id is None for i in instalacoes)
    assert set(await db.scalars(select(ModeloEquipamento.oficina))) == {"ELE"}


async def test_nada_da_carga_vai_para_a_ciencia(db, planilhas, autor):
    await carregar(db, planilhas(INVENTARIO, PANES), autor)
    for categoria in CategoriaCiencia:
        assert await encarregado._contar_pendentes(db, categoria, ("ELE",)) == 0, categoria


async def test_repetir_a_carga_nao_duplica(db, planilhas, autor):
    primeira = await carregar(db, planilhas(INVENTARIO, PANES), autor)
    segunda = await carregar(db, planilhas(INVENTARIO, [*PANES, ["5905", "NÃO INFORMADO", "Nova", datetime(2025, 6, 1), datetime(2025, 6, 2), None, None, None]]), autor)
    assert not segunda.erros and segunda.novos == Counter({"panes": 1})
    assert segunda.existentes["panes"] == 4 and segunda.existentes["execuções"] == primeira.novos["execuções"]


async def test_item_sem_data_de_controle_e_avisado(db, planilhas, autor):
    r = await carregar(db, planilhas(INVENTARIO | {"CONTROLES": INVENTARIO["CONTROLES"][:2]}), autor)
    assert [a for a in r.avisos if "SN-3" in a] == [
        "INVENTÁRIO, linha 8: o S/N SN-3 não tem data do controle CAP, que outros do mesmo P/N têm. Entra como vencido."]


async def test_pn_da_outra_oficina_so_muda_com_ordem(db, planilhas, autor):
    modelo = ModeloEquipamento(part_number="GER-7", nome_generico="GERADOR", oficina="ELT")
    equivalente = ModeloEquipamento(part_number="GER-8", nome_generico="GERADOR", oficina="ELT")
    db.add_all([modelo, equivalente])
    await db.flush()
    r = await carregar(db, planilhas(INVENTARIO), autor)
    assert len(r.erros) == 1 and "o P/N GER-7 é da ELT" in r.erros[0] and "--transferir GER-7" in r.erros[0]
    r = await carregar(db, planilhas(INVENTARIO), autor, frozenset({"GER-7"}))
    assert not r.erros and r.novos["P/N que mudam de oficina"] == 2 and modelo.oficina == equivalente.oficina == "ELE"
    assert [a for a in r.avisos if "GER-8" in a]


@pytest.mark.parametrize("aba, linha, mudancas, mensagem", [
    ("INVENTÁRIO", 5, {"aeronave": "9999"}, "a aeronave 9999 não existe"),
    ("INVENTÁRIO", 5, {"posicao": None, "aeronave": "ESTOQUE"}, "está instalado em uma aeronave"),
    ("INVENTÁRIO", 5, {"aeronave": "5905"}, "está em outra posição"),
    ("INVENTÁRIO", 7, {"sn": "G-2"}, "a posição GERADOR da 5902 já tem outro S/N"),
    ("INVENTÁRIO", 7, {"sn": "XXXXXXX1"}, "não é um número de série real"),
    ("POSIÇÕES", 7, {"siloms": "GX"}, "já existe a posição GERADOR em CES"),
    ("CONTROLES", 5, {"execucao": datetime(2025, 1, 1)}, "a planilha diz 01/01/2025"),
])
async def test_dado_diferente_do_sistema_e_erro(db, planilhas, autor, aba, linha, mudancas, mensagem):
    assert not (await carregar(db, planilhas(INVENTARIO), autor)).erros
    outra = _com(aba, linha, **mudancas)
    if "sn" in mudancas:
        outra["CONTROLES"] = outra["CONTROLES"][:3]
    r = await carregar(db, planilhas(outra), autor)
    assert any(e.startswith(f"{aba}, linha {linha}: ") and mensagem in e for e in r.erros), r.erros


async def test_intervalo_diferente_do_sistema_e_erro(db, planilhas, autor):
    await carregar(db, planilhas(INVENTARIO), autor)
    outra = {**INVENTARIO, "CONTROLES": [[*c[:4], 24, *c[5:]] if c[3] == "MESES" else c for c in INVENTARIO["CONTROLES"]]}
    r = await carregar(db, planilhas(outra), autor)
    assert "CONTROLES, linha 5: no sistema, o controle CAP do P/N BAT-100-01 é de 12 meses, e não 24." in r.erros


async def test_posicao_que_ja_existe_em_outra_oficina(db, planilhas, autor):
    radio = ModeloEquipamento(part_number="RAD-1", nome_generico="RÁDIO", oficina="ELT")
    db.add(radio)
    await db.flush()
    db.add(SlotInventario(nome_posicao="Gerador", sistema="CES", posicao_xlsx="GE", modelo_id=radio.id))
    await db.flush()
    r = await carregar(db, planilhas(INVENTARIO), autor)
    assert ["já existe a posição GERADOR em CES" in e for e in r.erros] == [True]


# ---- Panes antigas ----

async def test_panes_antigas_numeradas_por_ano_e_data(db, planilhas, autor):
    db.add(Pane(
        codigo="001/ELT/24", oficina_origem="ELT", aeronave_id=await db.scalar(select(Aeronave.id).limit(1)),
        descricao="Da Eletrônica", criado_por_id=autor.id, status="RESOLVIDA", oficina_resolveu="ELT"))
    antes = dict((await db.execute(select(Aeronave.matricula, Aeronave.status))).all())
    r = await carregar(db, planilhas(panes=PANES), autor)
    assert not r.erros and r.novos == Counter({"panes": 4})

    panes = {p.descricao: p for p in await db.scalars(select(Pane).where(Pane.oficina_origem == "ELE"))}
    assert {d: p.codigo for d, p in panes.items()} == {
        "Tomada solta": "001/ELE/24", "Gerador sem tensão": "002/ELE/24",
        "Bateria fraca": "001/ELE/25", "Farol apagado": "002/ELE/25"}
    assert all(p.status == "RESOLVIDA" and p.oficina_resolveu == "ELE" and p.criado_por_id == autor.id for p in panes.values())
    gerador = panes["Gerador sem tensão"]
    assert para_local(gerador.data_abertura).date() == date(2024, 12, 30)
    assert gerador.observacao_conclusao == "Regulador trocado" and gerador.concluido_por_id is None
    assert gerador.comentarios == "data aproximada\nResolvida por ABC.\nCarga inicial."
    assert panes["Tomada solta"].sistema_ata_id is None
    assert dict((await db.execute(select(Aeronave.matricula, Aeronave.status))).all()) == antes


async def test_quem_resolveu_so_vira_conta_na_mesma_oficina(db, planilhas, autor, criar_conta):
    da_bet, da_bei = (await criar_conta(atua=("ELT",)))["usuario"], (await criar_conta(atua=("ELE",)))["usuario"]
    da_bet.trigrama, da_bei.trigrama = "ABC", "XYZ"
    await db.flush()
    await carregar(db, planilhas(panes=PANES), autor)
    panes = {p.descricao: p for p in await db.scalars(select(Pane))}
    assert panes["Farol apagado"].concluido_por_id == da_bei.id
    assert panes["Farol apagado"].comentarios == "Carga inicial."
    assert panes["Gerador sem tensão"].concluido_por_id is None  # o ABC da ELT é outra pessoa


async def test_aeronave_e_ata_desconhecidas(db, planilhas, autor):
    r = await carregar(db, planilhas(panes=[["9999", "99 - Nada", *PANES[0][2:]]]), autor)
    assert r.erros == [
        "PANES, linha 5: a aeronave 9999 não existe no sistema.",
        "PANES, linha 5: o capítulo 99 - Nada não existe no sistema."]


async def test_planilhas_de_oficinas_ou_modelos_trocados(db, tmp_path, autor):
    bei = ler(_planilha(tmp_path / "a.xlsx", {"PANES": PANES}))
    bet = ler(_planilha(tmp_path / "b.xlsx", INVENTARIO, "ELT"))
    nenhuma = ler(_planilha(tmp_path / "c.xlsx", {"PANES": PANES}, "XYZ"))
    for conjunto, mensagem in (([bei, bet], "oficinas diferentes"), ([bei, bei], "mesmo modelo"), ([nenhuma], "não existe")):
        with pytest.raises(CargaError, match=mensagem):
            await carregar(db, conjunto, autor)


async def test_depois_de_ativada_a_eletronica_nao_ve_o_que_entrou(client, db, planilhas, autor, criar_conta):
    await carregar(db, planilhas(INVENTARIO, PANES), autor)
    await db.execute(update(Oficina).where(Oficina.sigla == "ELE").values(ativa=True))
    await db.commit()
    bet, bei = await criar_conta(atua=("ELT",)), await criar_conta(atua=("ELE",))
    for rota, trecho in (("/panes/", "ELE/2"), ("/vencimentos/matriz", "BATERIA"), ("/equipamentos/", "GER-7")):
        assert trecho in (await client.get(rota, headers=bei["headers"])).text, rota
        assert trecho not in (await client.get(rota, headers=bet["headers"])).text, rota


# ---- O comando, com um banco de verdade ----

@pytest.fixture
async def banco(tmp_path, monkeypatch):
    """Arquivo próprio, com o motor da aplicação: o ensaio precisa mesmo se desfazer."""
    arquivo = tmp_path / "uso.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{arquivo.as_posix()}")
    monkeypatch.setattr(database, "_engine", None)
    monkeypatch.setattr(database, "_AsyncSessionLocal", None)
    config.get_settings.cache_clear()
    await database.create_all_tables()
    async with database.get_session_factory()() as db:
        db.add_all([Oficina(sigla="ELT", nome="Eletrônica", ativa=True, ordem=1), Oficina(sigla="ELE", nome="Elétrica", ordem=2)])
        db.add_all(Aeronave(matricula=m, serial_number=m, modelo="A-29B") for m in ("5902", "5905"))
        db.add_all([SistemaAta(codigo="24", descricao="ELÉTRICO"), SistemaAta(codigo="33", descricao="ILUMINAÇÃO")])
        await db.flush()
        db.add(Usuario(
            nome="Quem carrega", posto="Sgt", especialidade="BET", funcao="ADMINISTRADOR", username="carga",
            senha_hash="x", vinculos_oficina=[UsuarioOficina(oficina="ELT")]))  # noqa: S106
        await db.commit()
    await database.dispose_engine()
    monkeypatch.setattr(database, "_AsyncSessionLocal", None)
    yield arquivo
    await database.dispose_engine()
    config.get_settings.cache_clear()


def _conteudo(arquivo: Path) -> list[str]:
    conexao = sqlite3.connect(arquivo)
    try:
        return list(conexao.iterdump())
    finally:
        conexao.close()


async def _rodar(monkeypatch, arquivos, resposta="CARREGAR", login="carga"):
    monkeypatch.setattr("builtins.input", lambda _: resposta)
    codigo = await comando.executar(arquivos, login, frozenset())
    monkeypatch.setattr(database, "_AsyncSessionLocal", None)  # cada execução é um processo
    return codigo


async def test_comando_so_grava_com_a_confirmacao(banco, tmp_path, monkeypatch, capsys):
    arquivos = [_planilha(tmp_path / "i.xlsx", INVENTARIO), _planilha(tmp_path / "p.xlsx", {"PANES": PANES})]
    antes = _conteudo(banco)

    assert await _rodar(monkeypatch, arquivos, "sim") == 1
    saida = capsys.readouterr().out
    assert "4 panes" in saida and "ainda inativa" in saida and "Nada foi gravado" in saida
    assert _conteudo(banco) == antes and not list(tmp_path.glob("uso.db.bak_*"))

    assert await _rodar(monkeypatch, arquivos) == 0
    assert "Carga gravada" in capsys.readouterr().out
    (copia,) = tmp_path.glob("uso.db.bak_*_pre_carga")
    assert _conteudo(copia) == antes
    depois = _conteudo(banco)
    assert sum("INSERT INTO \"panes\"" in linha for linha in depois) == 4

    assert await _rodar(monkeypatch, arquivos) == 0
    assert "Nada a gravar" in capsys.readouterr().out and _conteudo(banco) == depois


async def test_comando_com_um_erro_nao_grava_nada(banco, tmp_path, monkeypatch, capsys):
    ruim = _com("INVENTÁRIO", 7, aeronave="9999")
    antes = _conteudo(banco)
    assert await _rodar(monkeypatch, [_planilha(tmp_path / "i.xlsx", ruim)]) == 1
    assert "INVENTÁRIO, linha 7: a aeronave 9999 não existe" in capsys.readouterr().out
    assert _conteudo(banco) == antes


async def test_comando_explica_conta_errada_banco_ocupado_e_banco_antigo(banco, tmp_path, monkeypatch, capsys):
    arquivos = [_planilha(tmp_path / "p.xlsx", {"PANES": PANES})]
    assert await _rodar(monkeypatch, arquivos, login="ninguem") == 1
    assert "Não há conta ativa com o login ninguem" in capsys.readouterr().out

    conexao = sqlite3.connect(banco)
    conexao.execute("DROP TABLE pane_oficinas")
    conexao.commit()
    conexao.close()
    assert await _rodar(monkeypatch, arquivos) == 1
    assert "alembic upgrade head" in capsys.readouterr().out
