"""
app/shared/core/texto.py
Texto obrigatório dos formulários.
"""

from typing import Annotated

from pydantic import BeforeValidator, StringConstraints


def _exigir_texto(valor: object) -> object:
    if isinstance(valor, str) and not valor.strip():
        raise ValueError("não pode ficar em branco")
    return valor


# Tira os espaços das pontas; só espaços conta como vazio. Limites de tamanho
# vão no `Field` do campo, e são conferidos depois desta regra.
Texto = Annotated[str, StringConstraints(strip_whitespace=True), BeforeValidator(_exigir_texto)]
