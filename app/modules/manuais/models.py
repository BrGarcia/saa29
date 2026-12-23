"""O que cada militar guarda nos manuais: favoritos, leituras e anotações.

Os manuais em si não têm tabela aqui: estão no disco e no índice, que pode ser refeito a
qualquer momento. Por isso as linhas guardam o caminho no acervo, e não uma chave
estrangeira, e também o título visto na hora, para mostrar o que saiu do acervo.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.bootstrap.database import Base
from app.shared.core.tempo import agora_utc


class ManualFavorito(Base):
    """Manual, capítulo ou documento marcado com a estrela."""

    __tablename__ = "manuais_favoritos"
    __table_args__ = (
        UniqueConstraint("usuario_id", "tipo", "caminho", name="uq_manuais_favoritos_item"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    tipo: Mapped[str] = mapped_column(String(10), nullable=False)  # manual | capitulo | doc
    caminho: Mapped[str] = mapped_column(String(500), nullable=False)
    titulo: Mapped[str] = mapped_column(String(500), nullable=False)
    manual: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=agora_utc
    )


class ManualLeitura(Base):
    """Último ponto lido de um documento.

    Uma linha por militar e documento, e não uma por abertura: serve para o próprio militar
    retomar a leitura, não como registro de quem consultou o quê.
    """

    __tablename__ = "manuais_leituras"
    __table_args__ = (
        UniqueConstraint("usuario_id", "caminho", name="uq_manuais_leituras_documento"),
        Index("ix_manuais_leituras_recentes", "usuario_id", "aberto_em"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    caminho: Mapped[str] = mapped_column(String(500), nullable=False)
    titulo: Mapped[str] = mapped_column(String(500), nullable=False)
    manual: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    posicao: Mapped[str] = mapped_column(String(100), nullable=False, default="")  # page=3&zoom=…
    aberto_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=agora_utc
    )


class ManualAnotacao(Base):
    """Um realce, nota ou desenho, no formato em que o PDF.js o recria."""

    __tablename__ = "manuais_anotacoes"
    __table_args__ = (
        UniqueConstraint("usuario_id", "uid", name="uq_manuais_anotacoes_uid"),
        Index("ix_manuais_anotacoes_documento", "usuario_id", "caminho"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False
    )
    uid: Mapped[str] = mapped_column(String(32), nullable=False)  # dado pelo navegador
    caminho: Mapped[str] = mapped_column(String(500), nullable=False)
    titulo: Mapped[str] = mapped_column(String(500), nullable=False)
    manual: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    pagina: Mapped[int] = mapped_column(Integer, nullable=False)  # 0 = primeira
    dados: Mapped[str] = mapped_column(Text, nullable=False)
    # identidade do PDF anotado: se mudou, a revisão é outra e as posições podem ter mudado
    fingerprint: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=agora_utc
    )
