"""
app/modules/equipamentos/part_number.py
Equivalência entre Part Numbers.

O final do P/N, depois do último hífen, indica a versão do equipamento: MB211E-01
e MB211E-03 servem na mesma posição. O que vem antes identifica o equipamento.
"""


def pn_equivalente(pn_a: str, pn_b: str) -> bool:
    """True para P/N iguais ou que só diferem depois do último hífen.

    P/N sem hífen (ex.: DK120) só equivale a ele mesmo.
    """
    a, b = pn_a.strip().upper(), pn_b.strip().upper()
    if a == b:
        return True
    base_a, _, final_a = a.rpartition("-")
    base_b, _, final_b = b.rpartition("-")
    return bool(base_a and final_a and final_b) and base_a == base_b
