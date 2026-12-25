"""
Varredura de comportamento das duas oficinas (ADR-007): chama toda rota filtrada como quem é
da outra oficina. Nenhuma resposta traz o texto TESTE-BET ou TESTE-BEI da vizinha, abrir um
registro dela responde o mesmo que um que não existe e nenhuma gravação muda o banco.

Rota nova que use o escopo e não esteja em uma das tabelas daqui reprova.
"""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.bootstrap.database import Base
from app.modules.aeronaves.models import Aeronave
from app.modules.encarregado.models import EncarregadoCiencia
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.inspecoes import service as inspecoes
from app.modules.inspecoes.models import InspecaoTarefa, TarefaCatalogo, TarefaTemplate
from app.modules.inspecoes.schemas import InspecaoCreate
from app.modules.panes.models import Anexo, Pane
from app.modules.pedidos.models import Pedido
from app.modules.vencimentos.models import ControleVencimento, ExecucaoVencimentoHistorico, ProrrogacaoVencimento
from app.shared.core.enums import Janela
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import hoje_local
from scripts.oficinas.registros_teste import criar_equipamentos, criar_inspecao, criar_panes, criar_pedidos
from tests.security.test_varredura_oficinas import _rotas, _usa_escopo

HOJE = hoje_local().isoformat()
PERIODO = {"start_date": f"{hoje_local()}T00:00:00", "end_date": f"{hoje_local() + timedelta(days=360)}T00:00:00"}

# Listas, totais e exportações, com a janela de cada uma. None: mostra mais de uma janela.
LISTAS = {
    "GET /equipamentos/": Janela.INVENTARIO, "GET /equipamentos/slots/": Janela.INVENTARIO,
    "GET /equipamentos/itens/": Janela.INVENTARIO, "GET /equipamentos/inventario/historico": Janela.INVENTARIO,
    "GET /equipamentos/inventario/export": Janela.INVENTARIO,
    "GET /equipamentos/inventario/{aeronave}": Janela.INVENTARIO,
    "GET /vencimentos/regras": None, "GET /vencimentos/matriz": Janela.VENCIMENTOS,
    "GET /api/v1/calendario/eventos": Janela.VENCIMENTOS,
    "GET /panes/sistemas": Janela.PANES, "GET /panes/": Janela.PANES, "GET /panes/export": Janela.PANES,
    "GET /inspecoes/tipos": Janela.INSPECOES, "GET /inspecoes/tarefas-catalogo": Janela.INSPECOES,
    "GET /inspecoes/tipos/{tipo}/tarefas": Janela.INSPECOES, "GET /inspecoes/": Janela.INSPECOES,
    "GET /inspecoes/export": Janela.INSPECOES,
    "GET /pedidos/": Janela.PEDIDOS, "GET /pedidos/resumo": Janela.PEDIDOS, "GET /pedidos/export": Janela.PEDIDOS,
    "GET /api/v1/encarregado/pendentes": Janela.CIENCIA,
    "GET /dashboard/resumo": None, "GET /dashboard/frota": None,
}

REGISTROS = [
    "GET /equipamentos/{modelo}", "GET /vencimentos/itens/{item}", "GET /vencimentos/{controle}/historico",
    "GET /panes/{pane}", "GET /panes/{pane}/anexos", "GET /panes/{pane}/anexos/{anexo}/download",
    "GET /pedidos/{pedido}",
]

# A inspeção é da aeronave: todos a veem, cada um só com os próprios cartões (RN-I05).
INSPECAO = ["GET /inspecoes/{inspecao}", "GET /inspecoes/{inspecao}/tarefas"]
IMPRESSOS = ["GET /inspecoes/{inspecao}/pdf", "GET /inspecoes/{inspecao}/checklist"]

# Corpo válido: a recusa tem de vir da oficina, e não de um campo que faltou.
GRAVACOES = {
    "POST /equipamentos/itens/{item_livre}/instalar": {"aeronave_id": "{aeronave_livre}", "slot_id": "{slot}"},
    "PATCH /equipamentos/instalacoes/{instalacao}/remover": {"data_remocao": HOJE},
    "POST /equipamentos/inventario/ajuste": {
        "aeronave_id": "{aeronave}", "slot_id": "{slot}", "numero_serie_real": "SN-NOVO"},
    "PATCH /vencimentos/{controle}/executar": {"data_ultima_exec": HOJE},
    "POST /vencimentos/{controle}/prorrogar": {
        "numero_documento": "DOC-1", "data_concessao": HOJE, "dias_adicionais": 10},
    "DELETE /vencimentos/{controle}/prorrogar": None,
    "POST /panes/": {"aeronave_id": "{aeronave}", "descricao": "nova", "oficina": "{outra}"},
    "PUT /panes/{pane}": {"descricao": "mudou"},
    "POST /panes/{pane}/concluir": {"observacao_conclusao": "feito"},
    "POST /panes/{pane}/oficinas": {"oficinas": ["{minha}"], "motivo": "puxar para a minha"},
    "POST /panes/{pane}/anexos": "arquivo",
    "DELETE /panes/{pane}/anexos/{anexo}": None,
    "POST /panes/{pane}/responsaveis": {"usuario_id": "{eu}"},
    "DELETE /panes/{pane}": None,
    "POST /panes/{pane_excluida}/restaurar": None,
    "POST /inspecoes/tarefas-catalogo": {"titulo": "nova", "oficina": "{outra}"},
    "PUT /inspecoes/tarefas-catalogo/{tarefa}": {"titulo": "mudou"},
    "DELETE /inspecoes/tarefas-catalogo/{tarefa}": None,
    "POST /inspecoes/tipos/{tipo}/tarefas": {"tarefa_catalogo_id": "{tarefa}"},
    "PUT /inspecoes/tarefas-template/{template}": {"obrigatoria": False},
    "DELETE /inspecoes/tarefas-template/{template}": None,
    "PATCH /inspecoes/tipos/{tipo}/tarefas/reordenar": {"tarefas": [{"id": "{template}", "ordem": 3}]},
    "PUT /inspecoes/tarefas/{cartao}": {"status": "CONCLUIDA"},
    "POST /inspecoes/": {"aeronave_id": "{aeronave}", "tipos_inspecao_ids": ["{tipo}"], "oficinas": ["{outra}"]},
    "POST /inspecoes/{inspecao}/oficinas": {"oficina": "{outra}"},
    "PUT /inspecoes/{inspecao}": {"observacoes": "mudou"},
    "POST /inspecoes/{inspecao}/finalizar": {"oficina": "{outra}"},
    "POST /inspecoes/{inspecao}/cancelar": None,
    "POST /inspecoes/{inspecao}/tarefas": {"titulo": "novo cartão", "oficina": "{outra}"},
    "POST /pedidos/": {
        "numero_pedido": "NOVO-1", "aeronave_id": "{aeronave}", "part_number": "TESTE-{outra}-01", "nomenclatura": "X"},
    "PUT /pedidos/{pedido}": {"part_number": "X", "nomenclatura": "X"},
    "POST /pedidos/{pedido}/atender": None,
    "POST /pedidos/{pedido}/cancelar": {"motivo": "engano"},
    "DELETE /pedidos/{pedido}": None,
    "POST /pedidos/{pedido_excluido}/restaurar": None,
    "POST /api/v1/encarregado/ciencia": {
        "categoria": "INVENTARIO", "evento": "INSTALACAO", "registro_id": "{instalacao}"},
    "POST /api/v1/encarregado/ciencia/lote": {
        "categoria": "INVENTARIO", "oficina": "{outra}", "ate": datetime.now(UTC).isoformat()},
    "DELETE /api/v1/encarregado/ciencia/{ciencia}": None,
}

# As tarefas da outra não contam no tipo: a recusa é a mesma de um identificador inventado.
CONFLITO = {"PATCH /inspecoes/tipos/{tipo}/tarefas/reordenar"}

# Responde "feito" sem fazer nada, para não dizer que a ciência da outra existe.
SEM_EFEITO = {"POST /api/v1/encarregado/ciencia/lote/desfazer": {"ids": ["{ciencia}"]}}

SO_ADMINISTRADOR = {"POST /equipamentos/", "PATCH /equipamentos/{modelo}"}

# Leem um arquivo: os vazamentos deles têm teste próprio, com a planilha montada.
PLANILHAS = {
    "POST /equipamentos/inventario/conferencia-siloms": "test_inventario_oficinas.py",
    "POST /equipamentos/inventario/upload-xlsx/preview": "test_inventario_oficinas.py",
    "POST /equipamentos/inventario/upload-xlsx/process": "test_inventario_oficinas.py",
}


def _sem_nomes(rota: str) -> str:
    """"GET /panes/{pane}" e "GET /panes/{pane_id}" → "GET /panes/{}"."""
    return "".join(p if i % 2 == 0 else "{}" for i, p in enumerate(rota.replace("}", "{").split("{")))


def test_toda_rota_filtrada_esta_na_varredura():
    filtradas = {_sem_nomes(nome) for _, nome, rota in _rotas() if _usa_escopo(rota.dependant)}
    varridas = {_sem_nomes(r) for r in [
        *LISTAS, *REGISTROS, *INSPECAO, *IMPRESSOS, *GRAVACOES, *SEM_EFEITO, *PLANILHAS, *SO_ADMINISTRADOR]}
    assert filtradas - varridas == set(), "Rota filtrada sem teste de vazamento."
    assert varridas - filtradas == set(), "Rota que não existe mais."


@pytest.fixture
async def cenario(db, bei_ativa, criar_conta):
    """Registros das duas oficinas. `ids(sigla)` traz os que são só daquela."""
    aeronaves = [
        Aeronave(serial_number=f"SN-VAZ-{n}", matricula=f"590{n}", modelo="A-29", status="DISPONIVEL") for n in (1, 2, 3, 4)]
    db.add_all(aeronaves)
    await db.flush()
    enc = (await criar_conta("ENCARREGADO", atua=("BET", "BEI")))["usuario"]
    contas = {"t.mant.bet": enc, "t.mant.bei": enc, "t.enc": enc}
    await criar_panes(db, contas, aeronaves[0])
    await criar_equipamentos(db, aeronaves[0], enc)
    criar_pedidos(db, contas, aeronaves[0])
    await criar_inspecao(db, contas, aeronaves[0])
    await db.flush()
    todos = {}
    for sigla, da_inspecao in (("BET", aeronaves[1]), ("BEI", aeronaves[2])):
        async def um(consulta):
            return (await db.scalars(consulta)).first()

        marca = f"TESTE-{sigla}"
        modelo = await um(select(ModeloEquipamento).where(ModeloEquipamento.oficina == sigla))
        item = await um(select(ItemEquipamento).where(ItemEquipamento.modelo_id == modelo.id))
        slot = await um(select(SlotInventario).where(SlotInventario.modelo_id == modelo.id))
        instalacao = await um(select(Instalacao).where(Instalacao.item_id == item.id))
        controle = await um(select(ControleVencimento).where(ControleVencimento.item_id == item.id))
        pane = await um(select(Pane).where(Pane.descricao.startswith(f"{marca}:")))
        pedido = await um(select(Pedido).where(Pedido.numero_pedido == marca))
        tarefa = await um(select(TarefaCatalogo).where(TarefaCatalogo.oficina == sigla))
        template = await um(select(TarefaTemplate).where(TarefaTemplate.tarefa_catalogo_id == tarefa.id))

        escopo = Escopo.montar(["BET", "BEI"], atua=["BET", "BEI"])
        inspecao = await inspecoes.abrir_inspecao(
            db, InspecaoCreate(
                aeronave_id=da_inspecao.id, tipos_inspecao_ids=[template.tipo_inspecao_id], oficinas=[sigla]),
            enc.id, escopo)
        cartao = await um(select(InspecaoTarefa).where(InspecaoTarefa.inspecao_id == inspecao.id))
        inspecao_id = inspecao.id
        excluida = Pane(
            codigo=f"900/{sigla}/26", oficina_origem=sigla, aeronave_id=aeronaves[0].id, descricao=f"{marca}: excluída",
            status="ABERTA", ativo=False, vinculos_oficina=[type(pane.vinculos_oficina[0])(oficina=sigla)],
            criado_por_id=enc.id)
        novos = {
            "item_livre": ItemEquipamento(modelo_id=modelo.id, numero_serie=f"SN-{sigla}-LIVRE", status="ATIVO"),
            "anexo": Anexo(pane_id=pane.id, caminho_arquivo=f"{marca}.jpg", tipo="IMAGEM"),
            "ciencia": EncarregadoCiencia(
                categoria="VENCIMENTOS", evento="PRORROGACAO", registro_id=uuid.uuid4().hex, usuario_id=enc.id),
            "pane_excluida": excluida,
            "pedido_excluido": Pedido(
                numero_pedido=f"{marca}-EXC", aeronave_id=aeronaves[0].id, part_number="X", nomenclatura=marca,
                oficina=sigla, solicitante_id=enc.id, ativo=False),
        }
        prorrogacao = ProrrogacaoVencimento(
            controle_id=controle.id, numero_documento=f"{marca}-DOC", data_concessao=hoje_local(),
            data_nova_vencimento=hoje_local() + timedelta(days=300), dias_adicionais=30, registrado_por_id=enc.id)
        execucao = ExecucaoVencimentoHistorico(
            controle_id=controle.id, data_execucao=hoje_local(), data_vencimento_calculada=hoje_local(),
            periodicidade_meses=12, executado_por_id=enc.id, observacao=f"{marca}: executado")
        db.add_all([*novos.values(), prorrogacao, execucao])
        await db.flush()
        novos["ciencia"].registro_id = prorrogacao.id.hex
        todos[sigla] = {
            nome: str(objeto.id) for nome, objeto in {
                "modelo": modelo, "item": item, "slot": slot, "instalacao": instalacao, "controle": controle,
                "pane": pane, "pedido": pedido, "tarefa": tarefa, "template": template, "cartao": cartao, **novos,
            }.items()
        } | {"inspecao": str(inspecao_id)}
        comum = {
            "aeronave": str(aeronaves[0].id), "aeronave_livre": str(aeronaves[3].id), "tipo": str(template.tipo_inspecao_id)}
        await db.flush()
    await db.commit()
    return {sigla: ids | comum for sigla, ids in todos.items()}


DE_TODOS = {"aeronave", "aeronave_livre", "tipo", "inspecao"}


def _montar(modelo, valores: dict):
    if isinstance(modelo, str):
        for nome, valor in valores.items():
            modelo = modelo.replace("{%s}" % nome, valor)
        return modelo
    if isinstance(modelo, dict):
        return {k: _montar(v, valores) for k, v in modelo.items()}
    if isinstance(modelo, list):
        return [_montar(v, valores) for v in modelo]
    return modelo


async def _chamar(client, conta, rota: str, valores: dict, corpo=None, **parametros):
    metodo, caminho = _montar(rota, valores).split(" ", 1)
    envio = {"files": {"arquivo": ("a.jpg", b"\xff\xd8\xff\xe0", "image/jpeg")}} if corpo == "arquivo" else (
        {"json": _montar(corpo, valores)} if corpo is not None else {})
    if "calendario" in caminho:
        parametros |= PERIODO
    if "export" in caminho:
        parametros |= {"fmt": "csv"}
    if caminho.endswith("/inventario/export"):
        parametros |= {"aeronave_id": valores["aeronave"]}
    return await client.request(metodo, caminho, params=parametros, headers=conta["headers"], **envio)


async def _retrato(db) -> dict:
    """Todas as linhas de todas as tabelas."""
    db.expire_all()
    return {
        t.name: sorted(map(repr, (await db.execute(select(t))).all())) for t in Base.metadata.sorted_tables}


def _vazou(resposta, outra: str, ids: dict) -> bool:
    proibidos = [f"TESTE-{outra}", f"SN-{outra}"] + [v for k, v in ids.items() if k not in DE_TODOS]
    return any(p in resposta.text for p in proibidos)


@pytest.mark.parametrize(("minha", "outra"), [("BET", "BEI"), ("BEI", "BET")])
async def test_mantenedor_nao_le_nada_da_outra(client, criar_conta, cenario, minha, outra):
    eu = await criar_conta("MANTENEDOR", atua=(minha,))
    ids = cenario[outra] | {"minha": minha, "outra": outra, "eu": eu["id"]}
    falhas = []
    for rota in LISTAS:
        for parametros in ({}, {"oficina": outra}):
            r = await _chamar(client, eu, rota, ids, **parametros)
            if r.status_code != 200 or _vazou(r, outra, cenario[outra]):
                falhas.append((rota, parametros, r.status_code))
    inventados = {nome: str(uuid.uuid4()) for nome in cenario[outra]}
    for rota in REGISTROS:
        r = await _chamar(client, eu, rota, ids)
        inventado = await _chamar(client, eu, rota, inventados)
        if (r.status_code, r.text) != (inventado.status_code, inventado.text):
            falhas.append((rota, r.status_code, r.text[:160], inventado.text[:160]))
        # O mesmo endereço abre o da própria oficina. Só o arquivo do anexo não existe no disco.
        r = await _chamar(client, eu, rota, cenario[minha])
        if "download" not in rota and (r.status_code != 200 or r.text == inventado.text):
            falhas.append((rota, "da própria", r.status_code))
    for rota in INSPECAO:
        r = await _chamar(client, eu, rota, ids)
        if r.status_code != 200 or _vazou(r, outra, cenario[outra]):
            falhas.append((rota, r.status_code))
    for rota in IMPRESSOS:
        for parametros in ({}, {"oficina": outra}):
            r = await _chamar(client, eu, rota, ids, **parametros)
            if r.status_code != 404:
                falhas.append((rota, parametros, r.status_code))
    # As páginas só levam o identificador; o conteúdo vem das rotas acima.
    for pagina in ("GET /panes/{pane}/detalhes", "GET /inspecoes/{inspecao}/detalhes", "GET /m/pane/{pane}"):
        r = await _chamar(client, eu, pagina, ids)
        if f"TESTE-{outra}" in r.text:
            falhas.append((pagina, r.status_code))
    assert falhas == []


@pytest.mark.parametrize(("minha", "outra"), [("BET", "BEI"), ("BEI", "BET")])
async def test_encarregado_de_uma_so_nao_altera_a_outra(client, db, criar_conta, cenario, minha, outra):
    eu = await criar_conta("ENCARREGADO", atua=(minha,))
    await _conferir_gravacoes(client, db, eu, cenario[outra] | {"minha": minha, "outra": outra, "eu": eu["id"]}, {404, 403})


async def test_quem_so_consulta_nao_altera(client, db, criar_conta, cenario):
    """Com todas as janelas da BEI liberadas para consulta, nenhuma gravação passa."""
    eu = await criar_conta("ENCARREGADO", atua=("BET",), consultas=tuple(("BEI", j.value) for j in Janela))
    ids = cenario["BEI"] | {"minha": "BET", "outra": "BEI", "eu": eu["id"]}
    for rota in REGISTROS:
        r = await _chamar(client, eu, rota, ids)
        assert r.status_code == 200 or "download" in rota, (rota, r.status_code)
    await _conferir_gravacoes(client, db, eu, ids, {403})


async def _conferir_gravacoes(client, db, eu, ids, recusas) -> None:
    antes, falhas = await _retrato(db), []
    for rota, corpo in {**GRAVACOES, **SEM_EFEITO}.items():
        r = await _chamar(client, eu, rota, ids, corpo)
        esperado = {204} if rota in SEM_EFEITO else {409} if rota in CONFLITO else recusas
        # O que a própria pessoa digitou pode voltar na mensagem.
        digitou = f"TESTE-{ids['outra']}" in str(_montar(corpo, ids))
        # Recusa por perfil não prova nada sobre a oficina.
        if (r.status_code not in esperado or "Acesso restrito a" in r.text
                or not digitou and _vazou(r, ids["outra"], {})):
            falhas.append((rota, r.status_code, r.text[:160]))
        depois = await _retrato(db)
        if depois != antes:
            falhas.append((rota, "mudou", [t for t in antes if antes[t] != depois[t]]))
            antes = depois
    assert falhas == []


@pytest.mark.parametrize("janela", list(Janela))
async def test_consulta_liberada_vale_so_para_a_janela(client, criar_conta, cenario, janela):
    eu = await criar_conta("MANTENEDOR", atua=("BET",), consultas=(("BEI", janela.value),))
    falhas = []
    for rota, da_rota in LISTAS.items():
        r = await _chamar(client, eu, rota, cenario["BEI"])
        assert r.status_code == 200
        if da_rota not in (None, janela) and _vazou(r, "BEI", cenario["BEI"]):
            falhas.append(rota)
    assert falhas == []
