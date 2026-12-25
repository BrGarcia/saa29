"""
Leitura das planilhas de docs/modelos_carga e conferência do que dá para conferir sem o
banco: campos que faltam, datas, repetições e ligações entre as abas.

A coluna Situação da planilha não é usada: ela só se atualiza no Excel. As mesmas regras
são conferidas aqui, linha por linha.
"""

import warnings
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.datetime import from_excel
from openpyxl.utils.exceptions import InvalidFileException

from app.modules.equipamentos.part_number import pn_equivalente
from app.shared.core.tempo import hoje_local

ESTOQUE = "ESTOQUE"
MESES, HORAS = "MESES", "HORAS DE VOO"
SEM_ATA = "NÃO INFORMADO"
DATA_MINIMA = date(2000, 1, 1)


class CargaError(Exception):
    """Problema que impede até a conferência, como um arquivo que não é um dos modelos."""


@dataclass(frozen=True)
class Campo:
    titulo: str
    tipo: str = "texto"  # texto, codigo (vai em maiúsculas), data ou inteiro
    maximo: int = 500
    obrigatorio: bool = True


ABAS_INVENTARIO = {
    "EQUIPAMENTOS": {
        "pn": Campo("P/N", "codigo", 50),
        "nome": Campo("Nome do equipamento", maximo=100),
        "descricao": Campo("Descrição", obrigatorio=False),
    },
    "POSIÇÕES": {
        "nome": Campo("Nome da posição", maximo=100),
        "pn": Campo("P/N", "codigo", 50),
        "local": Campo("Local", "codigo", 50),
        "siloms": Campo("Posição no SILOMS", "codigo", 20),
        "observacao": Campo("Observação", maximo=200, obrigatorio=False),
    },
    "INVENTÁRIO": {
        "aeronave": Campo("Aeronave ou ESTOQUE", "codigo", 20),
        "posicao": Campo("Posição", maximo=100, obrigatorio=False),
        "pn": Campo("P/N", "codigo", 50),
        "sn": Campo("S/N", "codigo", 100),
        "instalacao": Campo("Data de instalação", "data", obrigatorio=False),
        "observacao": Campo("Observação", obrigatorio=False),
    },
    "TIPOS": {
        "sigla": Campo("Sigla", "codigo", 10),
        "nome": Campo("Nome", maximo=300),
        "aviso": Campo("Avisar quantos dias antes", "inteiro"),
    },
    "CONTROLES": {
        "pn": Campo("P/N", "codigo", 50),
        "sn": Campo("S/N", "codigo", 100),
        "tipo": Campo("Tipo", "codigo", 10),
        "conta": Campo("Conta por", "codigo", 20),
        "intervalo": Campo("Intervalo", "inteiro"),
        "execucao": Campo("Data da última execução", "data"),
        "quem": Campo("Quem executou", maximo=100, obrigatorio=False),
        "observacao": Campo("Observação", maximo=350, obrigatorio=False),
    },
    "EFETIVO": {"nome": Campo("Nome completo", maximo=150)},
}
ABAS_PANES = {
    "PANES": {
        "aeronave": Campo("Aeronave", "codigo", 20),
        "ata": Campo("ATA", maximo=150),
        "descricao": Campo("Descrição da pane", maximo=5000),
        "abertura": Campo("Data de abertura", "data"),
        "conclusao": Campo("Data de conclusão", "data"),
        "solucao": Campo("Solução aplicada", maximo=5000, obrigatorio=False),
        "quem": Campo("Quem resolveu", maximo=100, obrigatorio=False),
        "observacao": Campo("Observação", maximo=5000, obrigatorio=False),
    },
}


@dataclass
class Planilha:
    arquivo: str
    oficina: str
    abas: dict[str, list[SimpleNamespace]]
    erros: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def de_panes(self) -> bool:
        return "PANES" in self.abas


def onde(aba: str, linha: SimpleNamespace) -> str:
    return f"{aba}, linha {linha.linha}"


def ler(arquivo: Path) -> Planilha:
    """Abre a planilha, descobre qual dos dois modelos é e confere cada linha."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")  # listas e cores do modelo que o openpyxl não lê
            livro = load_workbook(arquivo, data_only=True)
    except FileNotFoundError:
        raise CargaError(f"Arquivo não encontrado: {arquivo}") from None
    except PermissionError:
        raise CargaError(f"Não foi possível abrir {arquivo.name}. Feche-o no Excel e tente de novo.") from None
    except (InvalidFileException, BadZipFile, KeyError, OSError):
        raise CargaError(f"{arquivo.name} não é uma planilha .xlsx válida, ou está com senha.") from None

    modelo = next((m for m in (ABAS_PANES, ABAS_INVENTARIO) if all(aba in livro.sheetnames for aba in m)), None)
    if modelo is None or "LEIA-ME" not in livro.sheetnames:
        raise CargaError(f"{arquivo.name} não é um dos modelos de docs/modelos_carga.")

    planilha = Planilha(arquivo.name, _oficina(livro["LEIA-ME"], arquivo.name), {})
    for aba, campos in modelo.items():
        planilha.abas[aba] = _ler_aba(livro[aba], aba, campos, planilha)
    (_conferir_panes if planilha.de_panes else _conferir_inventario)(planilha)
    return planilha


def _oficina(leia_me, arquivo: str) -> str:
    for rotulo, valor, *_ in leia_me.iter_rows(max_col=2, values_only=True):
        if str(rotulo or "").casefold().startswith("oficina"):
            if str(valor or "").strip():
                return str(valor).strip().upper()
            break
    raise CargaError(f"{arquivo}: falta a sigla da oficina na aba LEIA-ME.")


def _titulo(valor: object) -> str:
    return " ".join(str(valor or "").replace("*", " ").split()).casefold()


def _ler_aba(folha, aba: str, campos: dict[str, Campo], planilha: Planilha) -> list[SimpleNamespace]:
    linhas = list(folha.iter_rows(values_only=True))
    procurados = {campo.titulo.casefold() for campo in campos.values()}
    cabecalho = next((i for i, ln in enumerate(linhas[:10]) if procurados <= {_titulo(v) for v in ln}), None)
    if cabecalho is None:
        raise CargaError(
            f"{planilha.arquivo}, aba {aba}: faltam colunas do modelo. Esperadas: "
            f"{', '.join(c.titulo for c in campos.values())}."
        )
    titulos = [_titulo(v) for v in linhas[cabecalho]]
    colunas = {nome: titulos.index(campo.titulo.casefold()) for nome, campo in campos.items()}
    situacao = titulos.index("situação") if "situação" in titulos else None
    automaticas = {i for i, t in enumerate(titulos) if t in ("", "situação", "próximo vencimento")}

    lidas = []
    for numero, valores in enumerate(linhas[cabecalho + 1:], cabecalho + 2):
        preenchidos = [v for i, v in enumerate(valores) if i not in automaticas and str(v if v is not None else "").strip()]
        if not preenchidos:
            continue
        if situacao is not None and str(valores[situacao] or "").startswith("EXEMPLO"):
            if not any("exemplo" in str(v).casefold() for v in preenchidos):
                planilha.erros.append(
                    f"{aba}, linha {numero}: é a linha cinza do exemplo, que não é carregada. "
                    "Passe os dados para uma linha amarela."
                )
            continue
        linha = SimpleNamespace(linha=numero)
        for nome, campo in campos.items():
            setattr(linha, nome, _valor(valores[colunas[nome]], campo, onde(aba, linha), planilha))
        lidas.append(linha)
    return lidas


def _valor(bruto: object, campo: Campo, lugar: str, planilha: Planilha):
    """Valor pronto para uso, ou None. O que não serve entra na lista de erros."""
    if bruto is None or (isinstance(bruto, str) and not bruto.strip()):
        if campo.obrigatorio:
            planilha.erros.append(f"{lugar}: falta preencher {campo.titulo}.")
        return None
    if campo.tipo == "data":
        dia = _data(bruto)
        if dia is None:
            planilha.erros.append(f"{lugar}: {campo.titulo} não é uma data. Use dia/mês/ano.")
        elif dia < DATA_MINIMA:
            planilha.erros.append(f"{lugar}: {campo.titulo} é anterior a 2000 ({dia:%d/%m/%Y}).")
        elif dia > hoje_local():
            planilha.erros.append(f"{lugar}: {campo.titulo} está no futuro ({dia:%d/%m/%Y}).")
        else:
            return dia
        return None
    if campo.tipo == "inteiro":
        try:
            numero = float(str(bruto).replace(",", "."))
        except ValueError:
            numero = -1.0
        if numero < 0 or not numero.is_integer():
            planilha.erros.append(f"{lugar}: {campo.titulo} precisa ser um número inteiro.")
            return None
        return int(numero)

    if isinstance(bruto, (datetime, date)):
        planilha.erros.append(f"{lugar}: o Excel trocou {campo.titulo} por uma data. Escreva como texto.")
        return None
    if isinstance(bruto, float) and bruto.is_integer():
        bruto = int(bruto)
    texto = str(bruto).strip()
    if texto.startswith("#"):
        planilha.erros.append(f"{lugar}: {campo.titulo} tem um erro do Excel ({texto}).")
        return None
    if len(texto) > campo.maximo:
        planilha.erros.append(f"{lugar}: {campo.titulo} passa de {campo.maximo} caracteres.")
        return None
    if isinstance(bruto, (int, float)) and campo.titulo in ("P/N", "S/N"):
        planilha.avisos.append(f"{lugar}: {campo.titulo} {texto} veio como número. Confira os zeros à esquerda.")
    return texto.upper() if campo.tipo == "codigo" else texto


def _data(bruto: object) -> date | None:
    if isinstance(bruto, datetime):
        return bruto.date()
    if isinstance(bruto, date):
        return bruto
    if isinstance(bruto, (int, float)):  # data colada em célula sem formato de data
        convertida = from_excel(bruto) if 1 <= bruto < 100_000 else None
        return convertida.date() if isinstance(convertida, datetime) else None
    try:
        return datetime.strptime(str(bruto).strip(), "%d/%m/%Y").date()
    except ValueError:
        return None


def _repetidas(aba: str, linhas: Iterable[SimpleNamespace], chave, o_que: str, planilha: Planilha) -> None:
    primeira: dict = {}
    for linha in linhas:
        valor = chave(linha)
        if valor is None:
            continue
        if valor in primeira:
            planilha.erros.append(f"{onde(aba, linha)}: {o_que}, igual à linha {primeira[valor]}.")
        else:
            primeira[valor] = linha.linha


def _chave(*valores: object) -> tuple | None:
    """Sem um dos valores, a falta já foi apontada, e a linha não entra nas comparações."""
    return None if None in valores else tuple(v.casefold() if isinstance(v, str) else v for v in valores)


def _conferir_inventario(p: Planilha) -> None:
    equipamentos, posicoes, inventario = p.abas["EQUIPAMENTOS"], p.abas["POSIÇÕES"], p.abas["INVENTÁRIO"]
    tipos, controles = p.abas["TIPOS"], p.abas["CONTROLES"]

    _repetidas("EQUIPAMENTOS", equipamentos, lambda ln: _chave(ln.pn), "P/N repetido", p)
    _repetidas("POSIÇÕES", posicoes, lambda ln: _chave(ln.nome), "nome de posição repetido", p)
    _repetidas("INVENTÁRIO", inventario, lambda ln: _chave(ln.pn, ln.sn), "S/N repetido", p)
    _repetidas(
        "INVENTÁRIO", (ln for ln in inventario if ln.aeronave != ESTOQUE),
        lambda ln: _chave(ln.aeronave, ln.posicao), "posição ocupada duas vezes", p,
    )
    _repetidas("TIPOS", tipos, lambda ln: _chave(ln.sigla), "sigla repetida", p)
    _repetidas("CONTROLES", controles, lambda ln: _chave(ln.pn, ln.sn, ln.tipo), "controle repetido", p)

    pns = {ln.pn for ln in equipamentos}
    pn_da_posicao = {ln.nome.casefold(): ln.pn for ln in posicoes if ln.nome}
    itens = {(ln.pn, ln.sn) for ln in inventario}
    siglas = {ln.sigla for ln in tipos}

    for aba, linhas in (("POSIÇÕES", posicoes), ("INVENTÁRIO", inventario)):
        for ln in linhas:
            if ln.pn and ln.pn not in pns:
                p.erros.append(f"{onde(aba, ln)}: o P/N {ln.pn} não está em EQUIPAMENTOS.")
    for ln in inventario:
        if ln.aeronave == ESTOQUE:
            if ln.posicao:
                p.erros.append(f"{onde('INVENTÁRIO', ln)}: item em ESTOQUE não tem posição.")
        elif not ln.posicao:
            p.erros.append(f"{onde('INVENTÁRIO', ln)}: falta a posição.")
        elif ln.posicao.casefold() not in pn_da_posicao:
            p.erros.append(f"{onde('INVENTÁRIO', ln)}: a posição {ln.posicao} não está em POSIÇÕES.")
        else:
            aceita = pn_da_posicao[ln.posicao.casefold()]
            if ln.pn and aceita and not pn_equivalente(ln.pn, aceita):
                p.erros.append(f"{onde('INVENTÁRIO', ln)}: a posição {ln.posicao} é do P/N {aceita}.")
    for ln in tipos:
        if ln.aviso is not None and ln.aviso > 365:
            p.erros.append(f"{onde('TIPOS', ln)}: o aviso vai até 365 dias.")

    intervalos: dict[tuple, dict[int, int]] = defaultdict(dict)
    for ln in controles:
        lugar = onde("CONTROLES", ln)
        if ln.pn and ln.sn and (ln.pn, ln.sn) not in itens:
            p.erros.append(f"{lugar}: o item {ln.pn}, S/N {ln.sn}, não está em INVENTÁRIO.")
        if ln.tipo and ln.tipo not in siglas:
            p.erros.append(f"{lugar}: o tipo {ln.tipo} não está em TIPOS.")
        if ln.conta and ln.conta not in (MESES, HORAS):
            p.erros.append(f"{lugar}: em Conta por, escolha {MESES} ou {HORAS}.")
        if ln.conta == MESES and ln.intervalo is not None:
            if not 1 <= ln.intervalo <= 600:
                p.erros.append(f"{lugar}: o intervalo precisa ficar entre 1 e 600 meses.")
            outros = intervalos[ln.pn, ln.tipo]
            outros.setdefault(ln.intervalo, ln.linha)
            if len(outros) > 1 and next(iter(outros)) != ln.intervalo:
                meses, linha = next(iter(outros.items()))
                p.erros.append(
                    f"{lugar}: intervalo de {ln.intervalo} meses, e a linha {linha} usa {meses} para o mesmo P/N e tipo."
                )


def _conferir_panes(p: Planilha) -> None:
    panes = p.abas["PANES"]
    for ln in panes:
        if ln.abertura and ln.conclusao and ln.conclusao < ln.abertura:
            p.erros.append(f"{onde('PANES', ln)}: a conclusão é anterior à abertura.")
    _repetidas("PANES", panes, lambda ln: _chave(ln.aeronave, ln.abertura, ln.descricao), "pane repetida", p)
