"""LC-116 e LC-117 — textos das mensagens e campos obrigatórios em branco."""

import ast
import re
from pathlib import Path

import pytest
from httpx import AsyncClient
from pydantic import BaseModel, ValidationError

from app.modules.auth.schemas import UsuarioCreate, UsuarioUpdate
from app.modules.equipamentos.schemas import RemocaoJustificada
from app.modules.inspecoes import schemas as inspecoes
from app.modules.publicacoes.schemas import PublicacaoAvulsaCreate, PublicacaoAvulsaUpdate

CAMPOS = [
    (inspecoes.TipoInspecaoCreate, ["codigo", "nome"]),
    (inspecoes.TipoInspecaoUpdate, ["codigo", "nome"]),
    (inspecoes.TarefaCatalogoCreate, ["titulo"]),
    (inspecoes.TarefaCatalogoUpdate, ["titulo"]),
    (inspecoes.InspecaoTarefaCreate, ["titulo"]),
    (UsuarioCreate, ["nome", "posto", "username"]),
    (UsuarioUpdate, ["nome", "posto"]),
    (PublicacaoAvulsaCreate, ["numero", "emissor", "titulo", "ementa"]),
    (PublicacaoAvulsaUpdate, ["numero", "emissor", "titulo", "ementa"]),
    (RemocaoJustificada, ["justificativa"]),
]


@pytest.mark.parametrize("valor", ["", " " * 25])
@pytest.mark.parametrize("modelo, campo", [(m, c) for m, campos in CAMPOS for c in campos])
def test_campo_obrigatorio_em_branco_e_recusado(modelo: type[BaseModel], campo: str, valor: str):
    with pytest.raises(ValidationError) as erro:
        modelo.model_validate({campo: valor})

    mensagens = [e["msg"] for e in erro.value.errors() if e["loc"] == (campo,)]
    assert mensagens == ["Value error, não pode ficar em branco"]


def test_espacos_das_pontas_saem_menos_os_da_senha():
    usuario = UsuarioCreate(
        nome="  Ana Lima ", posto=" 1S ", username=" ana ", password=" segredo ", funcao="MANTENEDOR"
    )

    assert (usuario.nome, usuario.posto, usuario.username) == ("Ana Lima", "1S", "ana")
    assert usuario.password == " segredo "


@pytest.mark.asyncio
@pytest.mark.parametrize("dados", [{"nome": None}, {"posto": "  "}, {"funcao": None}])
async def test_editar_militar_sem_campo_obrigatorio(client: AsyncClient, usuario_e_token: dict, dados: dict):
    url = f"/auth/usuarios/{usuario_e_token['usuario'].id}"

    resposta = await client.put(url, headers=usuario_e_token["headers"], json=dados)

    assert resposta.status_code == 422
    assert "não pode ficar em branco" in resposta.text


SEM_ACENTO = re.compile(
    r"\b(nao|ja|inspecao|inspecoes|usuario|catalogo|obrigatori[oa]s?|concluidas?|posicao|posicoes|execucao|publicacao)\b",
    re.IGNORECASE,
)


def test_mensagens_de_erro_com_acento():
    """Confere os textos passados às exceções, que são os que chegam à tela."""
    achados = []
    for arquivo in sorted(Path("app").rglob("*.py")):
        for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
            if not isinstance(no, ast.Call) or not ast.unparse(no.func).endswith(("Error", "Exception")):
                continue
            for texto in ast.walk(no):
                if isinstance(texto, ast.Constant) and isinstance(texto.value, str) and SEM_ACENTO.search(texto.value):
                    achados.append(f"{arquivo}:{texto.lineno}: {texto.value}")
    assert achados == []
