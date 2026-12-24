"""
app/shared/core/tempo.py
Fonte única de data e hora do sistema (ADR-005).

Regra: grava-se em UTC e decide-se "hoje", "este mês" e "este ano" no fuso da
unidade. `date.today()` e `datetime.now()` sem fuso usam o relógio do servidor,
que pode estar em UTC, e por isso não devem ser usados em regra de negócio.
"""

from datetime import date, datetime, time, timezone
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import AfterValidator

from app.bootstrap.config import get_settings


def fuso_local() -> ZoneInfo:
    """Fuso da unidade, definido em APP_TIMEZONE."""
    return ZoneInfo(get_settings().app_timezone)


def agora_utc() -> datetime:
    """Instante atual em UTC, para gravar no banco."""
    return datetime.now(timezone.utc)


def para_local(valor: datetime) -> datetime:
    """Converte para o fuso da unidade. Sem fuso, o valor é lido como UTC,
    que é como o SQLite devolve as datas gravadas pelo sistema."""
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(fuso_local())


# Para schemas de saída. O SQLite devolve a hora em UTC sem dizer o fuso, e o
# navegador a leria como local.
DataHoraLocal = Annotated[datetime, AfterValidator(para_local)]


def entrada_em_utc(valor: datetime) -> datetime:
    """Data e hora informada pelo usuário, em UTC. Sem fuso, é a hora da
    unidade, ao contrário do que vem do banco (`para_local`)."""
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=fuso_local())
    return valor.astimezone(timezone.utc)


# Para schemas de entrada. Em parâmetro de rota não funciona: o FastAPI ignora o
# validador, e a rota deve chamar `entrada_em_utc`.
DataHoraEntrada = Annotated[datetime, AfterValidator(entrada_em_utc)]


def hoje_local() -> date:
    """Data de hoje na unidade."""
    return para_local(agora_utc()).date()


def inicio_do_dia_utc(dia: date) -> datetime:
    """Instante, em UTC, da meia-noite local de `dia`. Serve para filtrar
    colunas gravadas em UTC por um período do calendário local."""
    return datetime.combine(dia, time.min, tzinfo=fuso_local()).astimezone(timezone.utc)


def inicio_do_mes_utc() -> datetime:
    """Instante, em UTC, em que o mês atual começou na unidade."""
    return inicio_do_dia_utc(hoje_local().replace(day=1))
