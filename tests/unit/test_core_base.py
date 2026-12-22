"""
tests/unit/test_core_base.py
Bases comuns do sistema: fuso, busca sem acento, erros, versão e configuração.
"""
from datetime import date, datetime, timezone

import pytest
from pydantic import ValidationError

from app.bootstrap.config import Settings
from app.shared.core import tempo


# --- LC-93: fuso ---------------------------------------------------------- #

def test_hoje_local_usa_o_dia_da_unidade(monkeypatch):
    """23h de 31/12 em Brasília já é 1º de janeiro em UTC."""
    monkeypatch.setattr(tempo, "agora_utc", lambda: datetime(2027, 1, 1, 2, 0, tzinfo=timezone.utc))
    assert tempo.hoje_local() == date(2026, 12, 31)
    assert tempo.inicio_do_mes_utc() == datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)


def test_para_local_le_data_sem_fuso_como_utc():
    local = tempo.para_local(datetime(2026, 12, 22, 15, 30))
    assert (local.hour, local.minute) == (12, 30)
    assert local == tempo.para_local(datetime(2026, 12, 22, 15, 30, tzinfo=timezone.utc))


def test_fuso_invalido_impede_a_partida():
    with pytest.raises(ValidationError, match="APP_TIMEZONE"):
        Settings(app_secret_key="x" * 40, app_timezone="Brasil/Lugar_Nenhum")  # noqa: S106
