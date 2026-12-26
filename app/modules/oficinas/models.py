"""
app/modules/oficinas/models.py
Cadastro das oficinas de manutenção (ADR-007).
"""

from datetime import datetime

from sqlalchemy import DateTime, String, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.bootstrap.database import Base


class Oficina(Base):
    """
    Oficina que divide a frota com as outras: ELT (Eletrônica), ELE (Elétrica).

    BET e BEI são especialidades de militar, não oficinas.

    A sigla é a chave: aparece no código das panes e nas etiquetas, e não muda
    depois de usada. Uma oficina inativa não aparece para ninguém, nem para o
    Administrador, e nada do que é dela é apagado.
    """

    __tablename__ = "oficinas"

    sigla: Mapped[str] = mapped_column(
        String(10), primary_key=True, comment="Sigla usada nos códigos e nas etiquetas (ex.: ELT)",
    )
    nome: Mapped[str] = mapped_column(
        String(60), nullable=False, unique=True, comment="Nome usado nas telas e nos PDFs (ex.: Eletrônica)",
    )
    ativa: Mapped[bool] = mapped_column(
        nullable=False, default=False, server_default=false(),
        comment="Oficina em uso. A inativa não aparece para ninguém",
    )
    ordem: Mapped[int] = mapped_column(nullable=False, default=0, comment="Posição nas telas")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(), nullable=False)

    def __repr__(self) -> str:
        return f"<Oficina {self.sigla} ativa={self.ativa}>"
