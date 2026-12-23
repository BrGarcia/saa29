"""
app/shared/core/db_utils.py
Utilitários de banco compartilhados entre módulos.

Existe para que módulos não precisem importar helpers privados uns dos outros
(ex.: o antigo `panes.service._escape_like` usado por `equipamentos.service`).
"""

import unicodedata
from datetime import datetime

from sqlalchemy import ColumnElement, func

from app.shared.core.tempo import para_local


def sem_acento(texto: str | None) -> str | None:
    """Minúsculas e sem acento: "ELÉTRICO" e "eletrico" ficam iguais."""
    if texto is None:
        return None
    decomposto = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in decomposto if not unicodedata.combining(c)).casefold()


def ano_local(data_hora: str | None) -> int | None:
    """Ano, na unidade, de uma data e hora gravada em UTC (ADR-005)."""
    return para_local(datetime.fromisoformat(data_hora)).year if data_hora else None


def registrar_funcoes_sqlite(dbapi_connection) -> None:
    """Publica `sem_acento` e `ano_local` como funções SQL. O `lower` e o `LIKE`
    do SQLite só tratam letras sem acento, e o `strftime` não conhece o fuso da
    unidade. Chamada a cada conexão aberta."""
    dbapi_connection.create_function("sem_acento", 1, sem_acento, deterministic=True)
    dbapi_connection.create_function("ano_local", 1, ano_local)


def contem_texto(coluna, termo: str) -> ColumnElement[bool]:
    """Condição "coluna contém o termo", sem diferenciar acento nem maiúsculas."""
    return func.sem_acento(coluna).like(f"%{escape_like(sem_acento(termo) or '')}%", escape="\\")


def escape_like(text: str) -> str:
    """Escapa curingas de LIKE/ILIKE para evitar pattern matching indesejado (SEC-07).

    O resultado deve ser usado sempre com `escape="\\\\"` na query:

        coluna.ilike(f"%{escape_like(termo)}%", escape="\\\\")

    Args:
        text: Termo de busca informado pelo usuário.

    Returns:
        Termo com `\\`, `%` e `_` escapados.
    """
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
