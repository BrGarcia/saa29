"""
app/panes/models.py
Modelos ORM para gestão de panes aeronáuticas.

Entidades:
    - Pane: ocorrência de falha/pane em uma aeronave
    - Anexo: arquivo (imagem/documento) vinculado a uma pane
    - PaneResponsavel: relação N:N entre Pane e Usuário com papel definido
    - PaneOficina: oficinas que estão com a pane (ADR-007)
    - PaneMudanca: cada troca de oficina, com o que já foi testado
"""

from __future__ import annotations
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import String, DateTime, Text, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.bootstrap.database import Base
from app.shared.core.enums import StatusPane, TipoAnexo

if TYPE_CHECKING:
    from app.modules.aeronaves.models import Aeronave
    from app.modules.auth.models import Usuario


class SistemaAta(Base):
    """
    Tabela de Lookup para Sistemas ATA.
    """
    __tablename__ = "sistemas_ata"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    codigo: Mapped[str] = mapped_column(String(10), nullable=False, unique=True, index=True)
    descricao: Mapped[str] = mapped_column(String(100), nullable=False)
    ativo: Mapped[bool] = mapped_column(default=True)

    panes: Mapped[list["Pane"]] = relationship(back_populates="sistema_ata", lazy="select")



class Pane(Base):
    """
    Representa uma pane (ocorrência de falha) em uma aeronave.

    Fluxo de status (SPECS §8):
        ABERTA → RESOLVIDA

    RN-03: Apenas panes com status ABERTA podem ser editadas.
    RN-04: data_conclusao é preenchida automaticamente ao concluir.
    RN-05: Descrição padrão = "AGUARDANDO EDICAO" se campos vazios.
    """

    __tablename__ = "panes"

    # --- Chave primária ---
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)

    # --- Oficina (ADR-007) ---
    codigo: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        unique=True,
        comment="001/ELT/27: sequência por oficina de origem e por ano. Não muda",
    )
    oficina_origem: Mapped[str] = mapped_column(
        ForeignKey("oficinas.sigla", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Oficina que abriu a pane; continua podendo consultá-la",
    )
    oficina_resolveu: Mapped[str | None] = mapped_column(
        ForeignKey("oficinas.sigla", ondelete="RESTRICT"),
        nullable=True,
        comment="Oficina que resolveu a pane",
    )

    # --- Aeronave vinculada ---
    aeronave_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("aeronaves.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
        comment="Aeronave à qual a pane está vinculada (RN-01)",
    )

    # --- Status ---
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=StatusPane.ABERTA.value,
        index=True,
        comment="Status da pane: ABERTA | RESOLVIDA",
    )

    # --- Conteúdo ---
    sistema_ata_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("sistemas_ata.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
        comment="Sistema ATA referenciado",
    )
    descricao: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="AGUARDANDO EDICAO",
        comment="Descrição detalhada da pane (RN-05)",
    )

    # --- Datas ---
    data_abertura: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=func.now(),
        nullable=False,
        comment="Data/hora de abertura automática (RN-08)",
    )
    data_conclusao: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="Preenchido automaticamente ao concluir (RN-04)",
    )

    observacao_conclusao: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Ação corretiva ou observações de conclusão",
    )
    comentarios: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Comentários ou observações internas de manutenção",
    )
    ativo: Mapped[bool] = mapped_column(
        default=True,
        index=True,
        comment="Controle de exclusão lógica (soft delete)",
    )

    # --- Rastreabilidade ---
    criado_por_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=False,
        comment="Usuário que registrou a pane",
    )
    concluido_por_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=True,
        comment="Usuário que concluiu a pane",
    )

    # --- Auditoria ---
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        onupdate=func.now(),
        nullable=True,
        comment="Atualizado automaticamente em cada modificação",
    )

    # --- Relacionamentos ---
    aeronave: Mapped["Aeronave"] = relationship(  # type: ignore[name-defined]
        back_populates="panes",
        lazy="select",
    )
    sistema_ata: Mapped["SistemaAta | None"] = relationship(
        back_populates="panes",
        lazy="select",
    )
    criador: Mapped["Usuario"] = relationship(  # type: ignore[name-defined]
        foreign_keys=[criado_por_id],
        back_populates="panes_criadas",
        lazy="select",
    )
    responsavel_conclusao: Mapped["Usuario | None"] = relationship(  # type: ignore[name-defined]
        foreign_keys=[concluido_por_id],
        back_populates="panes_concluidas",
        lazy="select",
    )
    anexos: Mapped[list["Anexo"]] = relationship(
        back_populates="pane",
        lazy="select",
        cascade="all, delete-orphan",
    )
    responsaveis: Mapped[list["PaneResponsavel"]] = relationship(
        back_populates="pane",
        lazy="select",
        cascade="all, delete-orphan",
    )
    # Sempre carregada: todo acesso à pane depende dela.
    vinculos_oficina: Mapped[list["PaneOficina"]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
    )
    mudancas: Mapped[list["PaneMudanca"]] = relationship(
        lazy="select",
        cascade="all, delete-orphan",
        order_by="PaneMudanca.created_at",
    )

    @property
    def oficinas(self) -> list[str]:
        """Oficinas que estão com a pane agora, a de origem primeiro."""
        return sorted((v.oficina for v in self.vinculos_oficina), key=lambda s: (s != self.oficina_origem, s))

    def __repr__(self) -> str:
        return f"<Pane id={self.id} status={self.status!r} aeronave={self.aeronave_id}>"


class PaneOficina(Base):
    """Oficina que está com a pane. Duas linhas são uma pane em conjunto."""

    __tablename__ = "pane_oficinas"

    pane_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("panes.id", ondelete="CASCADE"), primary_key=True)
    oficina: Mapped[str] = mapped_column(
        ForeignKey("oficinas.sigla", ondelete="RESTRICT"), primary_key=True, index=True
    )


class PaneMudanca(Base):
    """Troca das oficinas que estão com a pane. `de` e `para` guardam as siglas, separadas por vírgula."""

    __tablename__ = "pane_mudancas"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    pane_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("panes.id", ondelete="CASCADE"), nullable=False, index=True)
    de: Mapped[str] = mapped_column(String(60), nullable=False)
    para: Mapped[str] = mapped_column(String(60), nullable=False)
    motivo: Mapped[str] = mapped_column(Text, nullable=False, comment="O que já foi testado")
    usuario_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=func.now(), nullable=False)

    usuario: Mapped["Usuario"] = relationship(lazy="select")  # type: ignore[name-defined]

    @property
    def trigrama(self) -> str | None:
        """Exige `usuario` já carregado, como em `PaneResponsavel.trigrama`."""
        return self.usuario.trigrama if self.usuario else None


class Anexo(Base):
    """
    Arquivo (imagem ou documento) vinculado a uma pane.
    O arquivo físico é armazenado no diretório de uploads (ou cloud).
    O caminho_arquivo aponta para a localização do arquivo.
    """

    __tablename__ = "anexos"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    pane_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("panes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    caminho_arquivo: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        comment="Caminho relativo ao diretório de uploads",
    )
    tipo: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=TipoAnexo.IMAGEM.value,
        comment="IMAGEM | DOCUMENTO",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=func.now(),
        nullable=False,
    )

    # --- Relacionamentos ---
    pane: Mapped["Pane"] = relationship(back_populates="anexos")

    def __repr__(self) -> str:
        return f"<Anexo id={self.id} tipo={self.tipo!r} pane={self.pane_id}>"


class PaneResponsavel(Base):
    """
    Relacionamento N:N entre Pane e Usuario com papel definido.
    Permite rastreabilidade de múltiplos responsáveis por uma pane.
    """

    __tablename__ = "pane_responsaveis"
    __table_args__ = (
        UniqueConstraint("pane_id", "usuario_id", name="uq_pane_responsavel_pane_usuario"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    pane_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("panes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    usuario_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("usuarios.id", ondelete="RESTRICT"),
        nullable=False,
    )
    papel: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        comment="Papel do responsável: ADMINISTRADOR | ENCARREGADO | MANTENEDOR",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=func.now(),
        nullable=False,
    )

    # --- Relacionamentos ---
    pane: Mapped["Pane"] = relationship(back_populates="responsaveis")
    usuario: Mapped["Usuario"] = relationship(back_populates="responsabilidades")  # type: ignore[name-defined]

    @property
    def trigrama(self) -> str | None:
        """Atalho para obter o trigrama do usuário vinculado.

        RISCO-16: `usuario` é `lazy="select"` (carregamento lazy síncrono) —
        sob `AsyncSession`, acessar esta property sem a relação já carregada
        em memória levanta `MissingGreenlet`. Todo call site atual garante o
        carregamento explicitamente (`db.refresh(resp, ["usuario"])` em
        `service.criar_pane`/`concluir_pane`/`adicionar_responsavel`, ou
        `selectinload(...).selectinload(PaneResponsavel.usuario)` em
        `listar_panes`/`buscar_pane`). Qualquer novo call site que serialize
        `PaneResponsavel`/`ResponsavelOut` precisa fazer o mesmo.
        """
        return self.usuario.trigrama if self.usuario else None

    def __repr__(self) -> str:
        return f"<PaneResponsavel pane={self.pane_id} usuario={self.usuario_id} papel={self.papel!r}>"
