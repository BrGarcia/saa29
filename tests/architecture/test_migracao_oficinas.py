"""Migração das duas oficinas sobre um banco que já tem dados (ADR-007)."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
ANTES = "b8e4d2c6a913"
AGORA = "2026-12-24 12:00:00"
NOMES_ANTIGOS = {
    "22": "VOO AUTOMÁTICO", "23": "COMUNICAÇÃO", "27": "COMANDOS DE VOO", "31": "INDICAÇÃO E REGISTRO",
    "34": "RÁDIO-NAVEGAÇÃO", "42": "AVIÔNICA INTEGRADA", "94": "HOTAS", "97": "SISTEMA DE GRAVAÇÃO",
}


@pytest.fixture
def banco(tmp_path):
    """Banco na versão anterior às oficinas, com `alembic(...)` e `sql(...)`."""
    caminho = tmp_path / "antigo.db"
    ambiente = {
        **os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{caminho.as_posix()}", "PYTHONUTF8": "1",
    }

    class Banco:
        def alembic(self, *argumentos):
            r = subprocess.run(  # noqa: S603  argumentos fixos deste arquivo
                [sys.executable, "-m", "alembic", *argumentos], cwd=RAIZ, env=ambiente,
                capture_output=True, text=True, encoding="utf-8", timeout=90,
            )
            assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]

        def sql(self, comando, *valores):
            conexao = sqlite3.connect(caminho)
            try:
                linhas = conexao.execute(comando, valores).fetchall()
                conexao.commit()
                return linhas
            finally:
                conexao.close()

        def usuario(self, id_, funcao):
            self.sql(
                "INSERT INTO usuarios (id, nome, posto, funcao, username, senha_hash, ativo, failed_login_attempts, "
                "created_at) VALUES (?, ?, 'Sgt', ?, ?, 'x', 1, 0, ?)", id_, funcao, funcao, id_, AGORA,
            )

    b = Banco()
    b.alembic("upgrade", ANTES)
    for id_, funcao in (("a" * 32, "ADMINISTRADOR"), ("b" * 32, "ENCARREGADO"), ("c" * 32, "MANTENEDOR")):
        b.usuario(id_, funcao)
    return b


def test_etapa_1_contas_e_capitulos_ata(banco):
    antigos = {**NOMES_ANTIGOS, "34": "NOME DA UNIDADE"}
    for i, (codigo, nome) in enumerate(antigos.items()):
        banco.sql("INSERT INTO sistemas_ata (id, codigo, descricao, ativo) VALUES (?, ?, ?, 1)", f"{i:032}", codigo, nome)
    banco.alembic("upgrade", "c1a7e5d3b901")

    assert banco.sql("SELECT sigla, nome, ativa FROM oficinas ORDER BY ordem") == [
        ("BET", "Eletrônica", 1), ("BEI", "Elétrica", 0)]
    vinculos = banco.sql("SELECT substr(usuario_id, 1, 1), oficina FROM usuario_oficinas ORDER BY 1, 2")
    assert vinculos == [("a", "BET"), ("b", "BEI"), ("b", "BET"), ("c", "BET")]
    assert banco.sql("SELECT COUNT(*) FROM usuario_consultas") == [(0,)]

    # O nome original muda; o que a unidade escreveu fica.
    ata = dict(banco.sql("SELECT codigo, descricao FROM sistemas_ata"))
    assert len(ata) == 42 and ata["94"] == "ARMAMENTO" and ata["34"] == "NOME DA UNIDADE"

    banco.alembic("downgrade", ANTES)
    assert dict(banco.sql("SELECT codigo, descricao FROM sistemas_ata")) == antigos


def test_voltar_a_versao_mantem_o_capitulo_ja_usado(banco):
    banco.alembic("upgrade", "c1a7e5d3b901")
    (usado,), = banco.sql("SELECT id FROM sistemas_ata WHERE codigo = '24'")
    banco.sql(
        "INSERT INTO publicacoes_avulsas (id, tipo, numero, ano, data_emissao, data_recebimento, emissor, titulo, ementa, "
        "sistema_ata_id, status, ativo, cadastrada_por_id, created_at) VALUES (?, 'BS', '1', 2026, '2026-01-01', "
        "'2026-01-01', 'X', 'X', 'X', ?, 'VIGENTE', 1, ?, ?)", "9" * 32, usado, "c" * 32, AGORA)
    banco.alembic("downgrade", ANTES)
    assert ("24",) in banco.sql("SELECT codigo FROM sistemas_ata")
    assert ("28",) not in banco.sql("SELECT codigo FROM sistemas_ata")


def _pane(banco, n, abertura, ativo=1, status="ABERTA"):
    banco.sql(
        "INSERT INTO panes (id, aeronave_id, status, descricao, data_abertura, criado_por_id, ativo, created_at) "
        "VALUES (?, ?, ?, 'x', ?, ?, ?, ?)", f"{n:032}", "d" * 32, status, abertura, "c" * 32, ativo, AGORA)


def test_etapa_2_panes_mantem_o_numero_da_tela(banco):
    banco.sql(
        "INSERT INTO aeronaves (id, serial_number, matricula, modelo, status, horas_voo_total, created_at) "
        "VALUES (?, '1', '5900', 'A-29', 'DISPONIVEL', 0, ?)", "d" * 32, AGORA)
    # 01/01/2026 às 01:30 em UTC ainda é 31/12/2025 na unidade. A excluída ocupa o número.
    _pane(banco, 4, "2026-03-01 12:00:00.000000", status="RESOLVIDA")
    _pane(banco, 3, "2026-02-01 12:00:00", ativo=0)
    _pane(banco, 2, "2026-02-01 12:00:00")
    _pane(banco, 1, "2026-01-01 01:30:00")
    banco.alembic("upgrade", "d4e8b2f7a603")
    assert banco.sql("SELECT CAST(id AS INTEGER), codigo, oficina_origem, oficina_resolveu FROM panes ORDER BY id") == [
        (1, "001/BET/25", "BET", None), (2, "001/BET/26", "BET", None),
        (3, "002/BET/26", "BET", None), (4, "003/BET/26", "BET", "BET")]
    assert banco.sql("SELECT oficina, COUNT(*) FROM pane_oficinas GROUP BY 1") == [("BET", 4)]
    banco.alembic("downgrade", ANTES)
    assert banco.sql("SELECT COUNT(*) FROM panes") == [(4,)]


def test_etapa_3_pn_da_bet_e_aviso_de_30_dias(banco):
    for i, pn in enumerate(("X-01", "Y-01")):
        banco.sql("INSERT INTO modelos_equipamento (id, part_number, nome_generico, created_at) VALUES (?, ?, 'RADIO', ?)",
                  f"{i:032}", pn, AGORA)
    banco.sql("INSERT INTO tipos_controle (id, nome, created_at) VALUES (?, 'TBV', ?)", "e" * 32, AGORA)
    banco.alembic("upgrade", "e7f1c4a9b206")
    assert banco.sql("SELECT part_number, oficina FROM modelos_equipamento ORDER BY 1") == [("X-01", "BET"), ("Y-01", "BET")]
    assert banco.sql("SELECT nome, dias_aviso FROM tipos_controle") == [("TBV", 30)]
    assert banco.sql("SELECT COUNT(*) FROM aeronave_horas") == [(0,)]
    banco.alembic("downgrade", ANTES)
    assert banco.sql("SELECT COUNT(*) FROM modelos_equipamento") == [(2,)]
    assert banco.sql("SELECT nome FROM tipos_controle") == [("TBV",)]


def test_etapa_4_inspecoes_da_bet_e_concluidas_ja_finalizadas(banco):
    banco.sql(
        "INSERT INTO aeronaves (id, serial_number, matricula, modelo, status, horas_voo_total, created_at) "
        "VALUES (?, '1', '5900', 'A-29', 'INSPEÇÃO', 0, ?)", "d" * 32, AGORA)
    banco.sql("INSERT INTO tarefas_catalogo (id, titulo, ativa, created_at) VALUES (?, 'Rádio', 1, ?)", "e" * 32, AGORA)
    for n, (status, fim, autor) in enumerate((
        ("ABERTA", None, None), ("CONCLUIDA", "2026-12-20 10:00:00", "b" * 32), ("CANCELADA", None, None))):
        banco.sql(
            "INSERT INTO inspecoes (id, aeronave_id, status, data_abertura, data_inicio, data_conclusao, aberto_por_id, "
            "concluido_por_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            f"{n:032}", "d" * 32, status, AGORA, AGORA, fim, "a" * 32, autor, AGORA)
        banco.sql(
            "INSERT INTO inspecao_tarefas (id, inspecao_id, ordem, titulo, obrigatoria, status, created_at) "
            "VALUES (?, ?, 1, 'Rádio', 1, 'PENDENTE', ?)", f"{n:032}", f"{n:032}", AGORA)
    banco.alembic("upgrade", "f3a9d6b1c874")
    assert banco.sql("SELECT oficina, finalizada_em, substr(finalizada_por_id, 1, 1) FROM inspecao_oficinas ORDER BY inspecao_id") == [
        ("BET", None, None), ("BET", "2026-12-20 10:00:00", "b"), ("BET", None, None)]
    for tabela, total in (("tarefas_catalogo", 1), ("inspecao_tarefas", 3)):
        assert banco.sql(f"SELECT oficina, COUNT(*) FROM {tabela} GROUP BY 1") == [("BET", total)]  # noqa: S608  nomes fixos
    banco.alembic("downgrade", ANTES)
    assert banco.sql("SELECT COUNT(*) FROM inspecao_tarefas") == [(3,)]


def test_etapa_5_pedidos_da_bet(banco):
    banco.sql(
        "INSERT INTO aeronaves (id, serial_number, matricula, modelo, status, horas_voo_total, created_at) "
        "VALUES (?, '1', '5900', 'A-29', 'DISPONIVEL', 0, ?)", "d" * 32, AGORA)
    banco.sql(
        "INSERT INTO pedidos (id, numero_pedido, aeronave_id, part_number, nomenclatura, tipo_pedido, quantidade, status, "
        "data_pedido, solicitante_id, ativo, created_at) VALUES (?, '7', ?, 'PN', 'X', 'NORMAL', 1, 'PENDENTE', "
        "'2026-12-01', ?, 1, ?)", "f" * 32, "d" * 32, "a" * 32, AGORA)
    banco.alembic("upgrade", "a7c2e5b8d914")
    assert banco.sql("SELECT oficina FROM pedidos") == [("BET",)]
    banco.alembic("downgrade", ANTES)
    assert banco.sql("SELECT numero_pedido FROM pedidos") == [("7",)]


def test_banco_de_teste_e_uma_copia(banco, tmp_path):
    """O script só lê o banco em uso. A cópia tem a Elétrica ativa e as contas fictícias."""
    antes = (tmp_path / "antigo.db").read_bytes()
    r = subprocess.run(  # noqa: S603  argumentos fixos deste arquivo
        [sys.executable, "-m", "scripts.oficinas.banco_teste", "--pasta", str(tmp_path / "teste")], cwd=RAIZ,
        env={**os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{(tmp_path / 'antigo.db').as_posix()}",
             "PYTHONUTF8": "1", "SAA29_SENHA_TESTE": "senha-de-teste"},
        capture_output=True, text=True, encoding="utf-8", timeout=90,
    )
    assert r.returncode == 0, (r.stdout + r.stderr)[-3000:]
    assert (tmp_path / "antigo.db").read_bytes() == antes
    copia = sqlite3.connect(tmp_path / "teste" / "teste.db")
    try:
        assert copia.execute("SELECT ativa FROM oficinas WHERE sigla = 'ELE'").fetchone() == (1,)
        contas = copia.execute("SELECT COUNT(*) FROM usuarios WHERE username LIKE 't.%'").fetchone()
        assert contas == (7,)
        assert copia.execute("SELECT COUNT(*) FROM usuarios").fetchone() == (10,)
    finally:
        copia.close()


def test_siglas_mudam_e_a_especialidade_fica(banco):
    banco.sql("UPDATE usuarios SET especialidade = 'BET'")
    banco.sql(
        "INSERT INTO aeronaves (id, serial_number, matricula, modelo, status, horas_voo_total, created_at) "
        "VALUES (?, '1', '5900', 'A-29', 'DISPONIVEL', 0, ?)", "d" * 32, AGORA)
    _pane(banco, 1, "2026-02-01 12:00:00", status="RESOLVIDA")
    banco.alembic("upgrade", "a7c2e5b8d914")
    banco.sql("INSERT INTO pane_mudancas (id, pane_id, de, para, motivo, usuario_id, created_at) "
              "VALUES (?, ?, 'BET', 'BET,BEI', 'x', ?, ?)", "7" * 32, f"{1:032}", "a" * 32, AGORA)

    def estado():
        return (
            banco.sql("SELECT sigla, nome, ativa, ordem FROM oficinas ORDER BY ordem"),
            banco.sql("SELECT codigo, oficina_origem, oficina_resolveu FROM panes"),
            banco.sql("SELECT oficina FROM pane_oficinas"),
            banco.sql("SELECT oficina, COUNT(*) FROM usuario_oficinas GROUP BY 1 ORDER BY 1"),
            banco.sql("SELECT de, para FROM pane_mudancas"),
        )

    antes = estado()
    banco.alembic("upgrade", "b2d9f4a6c731")
    assert estado() == (
        [("ELT", "Eletrônica", 1, 1), ("ELE", "Elétrica", 0, 2)], [("001/ELT/26", "ELT", "ELT")], [("ELT",)],
        [("ELE", 1), ("ELT", 3)], [("ELT", "ELT,ELE")])
    assert banco.sql("PRAGMA foreign_key_check") == []
    # Nenhuma coluna ligada às oficinas ficou fora da migração.
    ligadas = {(t, fk[3]) for (t,) in banco.sql("SELECT name FROM sqlite_master WHERE type = 'table'")
               for fk in banco.sql(f"PRAGMA foreign_key_list({t})") if fk[2] == "oficinas"}
    assert len(ligadas) == 10
    assert banco.sql("SELECT DISTINCT especialidade FROM usuarios") == [("BET",)]
    banco.alembic("downgrade", "a7c2e5b8d914")
    assert estado() == antes
