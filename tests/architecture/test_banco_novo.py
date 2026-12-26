"""Banco criado do zero e scripts que mexem nele, rodados como o responsável roda (LC-101, LC-103, LC-115)."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

import app.bootstrap.main  # noqa: F401  registra todos os modelos
from app.bootstrap.database import Base

RAIZ = Path(__file__).resolve().parents[2]


@pytest.fixture
def rodar(tmp_path):
    ambiente = {
        **os.environ,
        "APP_ENV": "development",
        "DATABASE_URL": f"sqlite+aiosqlite:///{(tmp_path / 'novo.db').as_posix()}",
        "UPLOAD_DIR": str(tmp_path / "uploads"),
        "DEFAULT_ADMIN_USER": "admin",
        "DEFAULT_ADMIN_PASSWORD": "Senha-so-de-teste-1",
        "ENABLE_TEST_USERS": "false",
        "PYTHONUTF8": "1",
    }

    def _rodar(*argumentos, entrada="", codigo=0):
        r = subprocess.run(  # noqa: S603  argumentos fixos deste arquivo
            [sys.executable, *argumentos], cwd=RAIZ, env=ambiente, input=entrada,
            capture_output=True, text=True, encoding="utf-8", timeout=90,
        )
        assert r.returncode == codigo, (r.stdout + r.stderr)[-3000:]
        return r.stdout

    return _rodar


def _sql(tmp_path, comando, *valores):
    banco = sqlite3.connect(tmp_path / "novo.db")
    try:
        linhas = banco.execute(comando, valores).fetchall()
        banco.commit()
        return linhas
    finally:
        banco.close()


def _contagens(tmp_path):
    tabelas = [t for (t,) in _sql(tmp_path, "SELECT name FROM sqlite_master WHERE type='table'")]
    return {t: _sql(tmp_path, f'SELECT COUNT(*) FROM "{t}"')[0][0] for t in tabelas}  # noqa: S608


def test_migrations_criam_um_banco_novo_igual_aos_modelos(rodar, tmp_path):
    rodar("-m", "alembic", "upgrade", "head")
    rodar("-m", "alembic", "check")
    assert set(Base.metadata.tables) <= set(_contagens(tmp_path))

    # A inicialização, que o servidor repete a cada partida, só cria o que falta e nada de teste.
    rodar("-m", "scripts.db.init_db")
    antes = _contagens(tmp_path)
    assert antes["aeronaves"] and antes["tipos_inspecao"] and antes["tipos_controle"] and antes["usuarios"] == 1
    assert not any(antes[t] for t in ("panes", "inspecoes", "tarefas_catalogo", "equipamento_controles", "pedidos"))
    _sql(tmp_path, "UPDATE tipos_inspecao SET nome = 'Nome da unidade', duracao_dias = 99 WHERE codigo = 'Y'")
    _sql(tmp_path, "UPDATE sistemas_ata SET descricao = 'DESCRIÇÃO DA UNIDADE' WHERE codigo = '34'")
    rodar("-m", "scripts.db.init_db")
    assert _contagens(tmp_path) == antes
    assert _sql(tmp_path, "SELECT nome, duracao_dias FROM tipos_inspecao WHERE codigo = 'Y'") == [("Nome da unidade", 99)]
    assert _sql(tmp_path, "SELECT descricao FROM sistemas_ata WHERE codigo = '34'") == [("DESCRIÇÃO DA UNIDADE",)]


def test_recriar_repetir_a_carga_e_limpar(rodar, tmp_path):
    rodar("scripts/init_local.py", entrada="não\n", codigo=1)
    assert not (tmp_path / "novo.db").exists() or not _contagens(tmp_path)

    rodar("scripts/init_local.py", entrada="RECRIAR\n")
    antes = _contagens(tmp_path)
    assert set(Base.metadata.tables) <= set(antes)
    assert antes["panes"] and antes["inspecoes"] and antes["itens_equipamento"]
    # Todo item com regra no P/N tem o controle
    assert _sql(tmp_path, """
        SELECT COUNT(*) FROM itens_equipamento i JOIN equipamento_controles r ON r.modelo_id = i.modelo_id
        LEFT JOIN controle_vencimentos c ON c.item_id = i.id AND c.tipo_controle_id = r.tipo_controle_id
        WHERE c.id IS NULL""") == [(0,)]

    # Repetir não duplica, não reabre inspeção e não enche a posição que foi esvaziada
    _sql(tmp_path, "UPDATE instalacoes SET data_remocao = data_instalacao "
                   "WHERE id = (SELECT id FROM instalacoes LIMIT 1)")
    rodar("scripts/seed/seed.py")
    assert _contagens(tmp_path) == antes

    # Limpeza: um anexo, uma aeronave estocada sem pendência e outra indisponível à mão
    anexo = tmp_path / "uploads" / "foto.png"
    anexo.parent.mkdir(exist_ok=True)
    anexo.write_bytes(b"foto")
    pane = _sql(tmp_path, "SELECT id FROM panes LIMIT 1")[0][0]
    _sql(tmp_path, "INSERT INTO anexos (id, pane_id, caminho_arquivo, tipo, created_at) VALUES (?, ?, ?, 'IMAGEM', "
                   "'2026-12-23 12:00:00')", "a" * 32, pane, str(anexo))
    livres = [m for (m,) in _sql(tmp_path, "SELECT matricula FROM aeronaves WHERE status = 'DISPONIVEL' AND id NOT IN "
                                           "(SELECT aeronave_id FROM panes) LIMIT 2")]
    for matricula, status in zip(livres, ("ESTOCADA", "INDISPONIVEL"), strict=True):
        _sql(tmp_path, "UPDATE aeronaves SET status = ? WHERE matricula = ?", status, matricula)
    antes = _contagens(tmp_path)

    script = "scripts/maintenance/limpar_dados_producao.py"
    rodar(script, entrada="sim\n", codigo=1)
    assert _contagens(tmp_path) == antes and anexo.exists()

    saida = rodar(script, entrada="LIMPAR\n")
    depois = _contagens(tmp_path)
    apagadas = {"panes", "anexos", "pane_responsaveis", "pane_oficinas", "pane_mudancas", "inspecoes", "inspecao_tarefas", "inspecao_evento_tipos", "inspecao_oficinas"}
    assert {t for t in antes if antes[t] != depois[t]} <= apagadas
    assert not any(depois[t] for t in apagadas)
    assert not anexo.exists()
    situacao = dict(_sql(tmp_path, "SELECT matricula, status FROM aeronaves"))
    assert [situacao.pop(m) for m in livres] == ["ESTOCADA", "INDISPONIVEL"]
    assert set(situacao.values()) == {"DISPONIVEL"}
    copia = next(tmp_path.glob("novo.db.bak_*_pre_limpeza"))
    assert copia.name in saida
    assert sqlite3.connect(copia).execute("SELECT COUNT(*) FROM panes").fetchone()[0] == antes["panes"]
