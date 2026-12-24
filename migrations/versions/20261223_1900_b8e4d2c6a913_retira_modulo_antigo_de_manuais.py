"""retira as tabelas do módulo antigo de manuais

O catálogo antigo era cópia dos PDFs e já não é lido: os manuais ficam no índice
próprio (ADR-006). Saem também o registro de acesso e os envios por ZIP. As
publicações avulsas e o que é do módulo novo (`manuais_favoritos`,
`manuais_leituras`, `manuais_anotacoes`) não mudam.

A volta recria as tabelas vazias; os dados antigos só existem na cópia do banco.

Revision ID: b8e4d2c6a913
Revises: c7f3a1e84d62
Create Date: 2026-12-23 19:00:00.000000
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b8e4d2c6a913"
down_revision: Union[str, None] = "c7f3a1e84d62"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Das que apontam para as apontadas: as chaves estrangeiras impedem o contrário.
TABELAS = (
    "publicacoes_acessos",
    "publicacoes_favoritos",
    "publicacoes_upload_jobs",
    "manuais_fim_map",
    "manuais_documentos",
    "manuais",
    "manuais_edicoes",
)

CRIACAO = (
    """
    CREATE TABLE manuais_edicoes (
        id CHAR(32) NOT NULL,
        rotulo VARCHAR(20) NOT NULL,
        data_publicacao DATETIME NOT NULL,
        snapshot_key VARCHAR(255),
        hash_sha256 VARCHAR(64),
        status VARCHAR(20) NOT NULL,
        publicado_por_id CHAR(32),
        relatorio_diff TEXT,
        created_at DATETIME NOT NULL,
        updated_at DATETIME,
        PRIMARY KEY (id),
        FOREIGN KEY(publicado_por_id) REFERENCES usuarios (id) ON DELETE RESTRICT,
        UNIQUE (rotulo)
    )
    """,
    """
    CREATE INDEX ix_manuais_edicoes_publicado_por_id ON manuais_edicoes (publicado_por_id)
    """,
    """
    CREATE INDEX ix_manuais_edicoes_status ON manuais_edicoes (status)
    """,
    """
    CREATE UNIQUE INDEX uq_manuais_edicoes_vigente_unica ON manuais_edicoes (status) WHERE status = 'VIGENTE'
    """,
    """
    CREATE TABLE "manuais" (
        id CHAR(32) NOT NULL,
        edicao_id CHAR(32) NOT NULL,
        codigo VARCHAR(40) NOT NULL,
        descricao_pt VARCHAR(200) NOT NULL,
        categoria VARCHAR(60) NOT NULL,
        path VARCHAR(255) NOT NULL,
        revisao VARCHAR(10),
        revisao_data DATE,
        created_at DATETIME NOT NULL,
        updated_at DATETIME,
        origem VARCHAR(20) DEFAULT 'MANUTENCAO' NOT NULL,
        PRIMARY KEY (id),
        CONSTRAINT uq_manuais_edicao_origem_codigo UNIQUE (edicao_id, origem, codigo),
        FOREIGN KEY(edicao_id) REFERENCES manuais_edicoes (id) ON DELETE CASCADE
    )
    """,
    """
    CREATE INDEX ix_manuais_edicao_id ON manuais (edicao_id)
    """,
    """
    CREATE INDEX ix_manuais_categoria ON manuais (categoria)
    """,
    """
    CREATE INDEX ix_manuais_origem ON manuais (origem)
    """,
    """
    CREATE TABLE manuais_documentos (
        id CHAR(32) NOT NULL,
        manual_id CHAR(32) NOT NULL,
        capitulo VARCHAR(80) NOT NULL,
        ata_codigo VARCHAR(4),
        file_key VARCHAR(500) NOT NULL,
        titulo VARCHAR(300) NOT NULL,
        sort_order INTEGER NOT NULL,
        paginas INTEGER,
        has_text BOOLEAN NOT NULL,
        revision_status VARCHAR(20) NOT NULL,
        hash_sha256 VARCHAR(64),
        created_at DATETIME NOT NULL,
        updated_at DATETIME,
        PRIMARY KEY (id),
        FOREIGN KEY(manual_id) REFERENCES manuais (id) ON DELETE CASCADE,
        CONSTRAINT uq_manuais_documentos_manual_file UNIQUE (manual_id, file_key)
    )
    """,
    """
    CREATE INDEX ix_manuais_documentos_ata_codigo ON manuais_documentos (ata_codigo)
    """,
    """
    CREATE INDEX ix_manuais_documentos_manual_id ON manuais_documentos (manual_id)
    """,
    """
    CREATE TABLE "manuais_fim_map" (
        id CHAR(32) NOT NULL,
        mensagem VARCHAR(20) NOT NULL,
        procedimento VARCHAR(30) NOT NULL,
        documento_id CHAR(32),
        edicao_id CHAR(32) NOT NULL,
        PRIMARY KEY (id),
        CONSTRAINT fk_manuais_fim_map_edicao_id FOREIGN KEY(edicao_id) REFERENCES manuais_edicoes (id) ON DELETE CASCADE,
        CONSTRAINT uq_manuais_fim_map_edicao_mensagem UNIQUE (edicao_id, mensagem),
        FOREIGN KEY(documento_id) REFERENCES manuais_documentos (id) ON DELETE SET NULL
    )
    """,
    """
    CREATE INDEX ix_manuais_fim_map_procedimento ON manuais_fim_map (procedimento)
    """,
    """
    CREATE INDEX ix_manuais_fim_map_edicao_id ON manuais_fim_map (edicao_id)
    """,
    """
    CREATE TABLE publicacoes_upload_jobs (
        id CHAR(32) NOT NULL,
        rotulo VARCHAR(20) NOT NULL,
        status VARCHAR(11) NOT NULL,
        etapa VARCHAR(100),
        progresso_pct INTEGER NOT NULL,
        erro TEXT,
        file_key VARCHAR(500) NOT NULL,
        upload_id_r2 VARCHAR(200),
        tamanho_declarado BIGINT NOT NULL,
        edicao_id CHAR(32),
        criado_por_id CHAR(32) NOT NULL,
        processo_pid INTEGER,
        created_at DATETIME NOT NULL,
        updated_at DATETIME NOT NULL, modo_processamento VARCHAR(20) DEFAULT 'AGENDADO' NOT NULL,
        PRIMARY KEY (id),
        FOREIGN KEY(criado_por_id) REFERENCES usuarios (id) ON DELETE RESTRICT,
        FOREIGN KEY(edicao_id) REFERENCES manuais_edicoes (id) ON DELETE SET NULL
    )
    """,
    """
    CREATE INDEX ix_publicacoes_upload_jobs_status ON publicacoes_upload_jobs (status)
    """,
    """
    CREATE UNIQUE INDEX uq_publicacoes_upload_jobs_ativo_unico ON publicacoes_upload_jobs (1) WHERE status IN ('ENVIANDO', 'AGUARDANDO_PROCESSAMENTO', 'PROCESSANDO')
    """,
    """
    CREATE TABLE publicacoes_favoritos (
        id CHAR(32) NOT NULL,
        usuario_id CHAR(32) NOT NULL,
        documento_id CHAR(32),
        avulsa_id CHAR(32),
        created_at DATETIME NOT NULL,
        PRIMARY KEY (id),
        CONSTRAINT ck_publicacoes_favoritos_alvo_unico CHECK ((documento_id IS NULL) != (avulsa_id IS NULL)),
        FOREIGN KEY(avulsa_id) REFERENCES publicacoes_avulsas (id) ON DELETE CASCADE,
        FOREIGN KEY(documento_id) REFERENCES manuais_documentos (id) ON DELETE CASCADE,
        FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE,
        CONSTRAINT uq_publicacoes_favoritos_usuario_avulsa UNIQUE (usuario_id, avulsa_id),
        CONSTRAINT uq_publicacoes_favoritos_usuario_documento UNIQUE (usuario_id, documento_id)
    )
    """,
    """
    CREATE INDEX ix_publicacoes_favoritos_usuario_id ON publicacoes_favoritos (usuario_id)
    """,
    """
    CREATE TABLE publicacoes_acessos (
        id CHAR(32) NOT NULL,
        usuario_id CHAR(32) NOT NULL,
        documento_id CHAR(32),
        documento_titulo VARCHAR(300) NOT NULL,
        edicao_id CHAR(32) NOT NULL,
        pagina INTEGER,
        quando DATETIME NOT NULL,
        PRIMARY KEY (id),
        FOREIGN KEY(documento_id) REFERENCES manuais_documentos (id) ON DELETE SET NULL,
        FOREIGN KEY(edicao_id) REFERENCES manuais_edicoes (id) ON DELETE RESTRICT,
        FOREIGN KEY(usuario_id) REFERENCES usuarios (id) ON DELETE CASCADE
    )
    """,
    """
    CREATE INDEX ix_publicacoes_acessos_documento_id ON publicacoes_acessos (documento_id)
    """,
    """
    CREATE INDEX ix_publicacoes_acessos_quando ON publicacoes_acessos (quando)
    """,
    """
    CREATE INDEX ix_publicacoes_acessos_usuario_id ON publicacoes_acessos (usuario_id)
    """,
)


def upgrade() -> None:
    for tabela in TABELAS:
        op.drop_table(tabela)


def downgrade() -> None:
    for comando in CRIACAO:
        op.execute(comando)
