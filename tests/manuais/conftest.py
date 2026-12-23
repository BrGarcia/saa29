"""Fixtures do módulo de manuais. Só PDFs sintéticos, gerados na hora."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import fabrica_pdf  # noqa: E402


@pytest.fixture(scope="session")
def acervo(tmp_path_factory) -> Path:
    """Acervo sintético, somente leitura para os testes."""
    return fabrica_pdf.criar_acervo(tmp_path_factory.mktemp("data"))


@pytest.fixture(scope="session")
def midia(tmp_path_factory) -> Path:
    """Mídia sintética com as três gerações de manuais."""
    return fabrica_pdf.criar_midia_legada(tmp_path_factory.mktemp("midia"))
