"""
Apaga as panes e as inspeções, para começar a usar o sistema sem os registros de teste.

    python scripts/maintenance/limpar_dados_producao.py

Feche o sistema antes. O script mostra o que vai sair, guarda uma cópia do banco e só
continua se for digitada a palavra LIMPAR.

Sai: panes, com anexos, responsáveis e mudanças de oficina; inspeções, com as tarefas e as oficinas; e a ciência dada a elas.
Fica: todo o resto, inclusive os tipos de inspeção, o catálogo de tarefas, os modelos,
o inventário, os vencimentos e os pedidos.
"""

import asyncio
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete, func, or_, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import app.bootstrap.main  # noqa: E402, F401  registra todos os modelos
from app.bootstrap.config import get_settings  # noqa: E402
from app.bootstrap.database import dispose_engine, get_engine, get_session_factory  # noqa: E402
from app.modules.aeronaves.models import Aeronave  # noqa: E402
from app.modules.encarregado.models import EncarregadoCiencia  # noqa: E402
from app.modules.inspecoes.models import Inspecao, InspecaoEventoTipo, InspecaoOficina, InspecaoTarefa  # noqa: E402
from app.modules.panes.models import Anexo, Pane, PaneMudanca, PaneOficina, PaneResponsavel  # noqa: E402
from app.modules.panes.service import sincronizar_status_aeronave  # noqa: E402
from app.shared.core.enums import CategoriaCiencia, StatusAeronave, StatusPane  # noqa: E402
from app.shared.core.storage import get_storage_service  # noqa: E402

PALAVRA = "LIMPAR"
SEM_ARQUIVO = ("processando", "ERRO")


async def contar(db: AsyncSession) -> dict[str, int]:
    tabelas = {"panes": Pane, "anexos de panes": Anexo, "inspeções": Inspecao, "tarefas de inspeções": InspecaoTarefa}
    return {nome: await db.scalar(select(func.count()).select_from(t)) or 0 for nome, t in tabelas.items()}


async def limpar(db: AsyncSession) -> list[str]:
    """Apaga os registros e devolve os arquivos dos anexos, que saem depois do commit."""
    arquivos = [c for c in (await db.scalars(select(Anexo.caminho_arquivo))).all() if c and c not in SEM_ARQUIVO]
    # Só muda a situação de quem está assim por causa do que vai sair (RN-15).
    com_pane = select(Pane.aeronave_id).where(Pane.status == StatusPane.ABERTA, Pane.ativo.is_(True))
    aeronaves = (
        await db.scalars(
            select(Aeronave.id).where(or_(Aeronave.status == StatusAeronave.INSPECAO, Aeronave.id.in_(com_pane)))
        )
    ).all()

    await db.execute(
        delete(EncarregadoCiencia).where(
            EncarregadoCiencia.categoria.in_([CategoriaCiencia.PANES.value, CategoriaCiencia.INSPECAO.value])
        )
    )
    for tabela in (
        InspecaoTarefa, InspecaoEventoTipo, InspecaoOficina, Inspecao,
        Anexo, PaneResponsavel, PaneMudanca, PaneOficina, Pane,
    ):
        await db.execute(delete(tabela))
    for aeronave_id in aeronaves:
        await sincronizar_status_aeronave(db, aeronave_id)
    return arquivos


async def apagar_arquivos(arquivos: list[str]) -> list[str]:
    """Devolve os que não foi possível apagar."""
    storage, falhas = get_storage_service(), []
    for caminho in arquivos:
        try:
            apagado = await storage.delete(caminho)
        except Exception as erro:  # um arquivo com problema não impede os outros
            print(f"   {caminho}: {erro}")
            apagado = False
        if not apagado:
            falhas.append(caminho)
    return falhas


def copiar_banco(url: str, motivo: str = "pre_limpeza") -> Path:
    origem = Path(make_url(url).database or "")
    if not origem.is_file():
        raise FileNotFoundError(f"Banco não encontrado: {origem}")
    copia = origem.with_name(f"{origem.name}.bak_{datetime.now():%Y%m%d_%H%M%S}_{motivo}")
    de, para = sqlite3.connect(origem), sqlite3.connect(copia)
    try:
        de.backup(para)
        if para.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("A cópia do banco saiu com defeito.")
    finally:
        para.close()
        de.close()
    return copia


async def main() -> int:
    url = get_settings().database_url
    get_engine().sync_engine.echo = False  # com APP_DEBUG ligado, o SQL esconderia a lista
    async with get_session_factory()() as db:
        quantos = await contar(db)
        print(f"Banco: {make_url(url).database}\nVai apagar:")
        for nome, total in quantos.items():
            print(f"   {total} {nome}")
        if not any(quantos.values()):
            print("Nada a apagar.")
            return 0
        try:
            resposta = await asyncio.to_thread(input, f"Digite {PALAVRA} para continuar: ")
        except EOFError:
            resposta = ""
        if resposta.strip() != PALAVRA:
            print("Nada foi alterado.")
            return 1
        print(f"Cópia do banco: {await asyncio.to_thread(copiar_banco, url)}")
        arquivos = await limpar(db)
        await db.commit()
    falhas = await apagar_arquivos(arquivos)
    await dispose_engine()
    print(f"Pronto. {len(arquivos) - len(falhas)} arquivos de anexos apagados.")
    if falhas:
        print("Não foi possível apagar estes arquivos:", *falhas, sep="\n   ")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
