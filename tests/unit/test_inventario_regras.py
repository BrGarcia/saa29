"""
tests/unit/test_inventario_regras.py
Regras do inventário corrigidas na etapa 4: autoria e data da remoção, P/N
equivalente, carga por planilha sem número inventado e perfil do Mantenedor.
"""
import io
import uuid
from datetime import datetime, timedelta

import pytest
from httpx import AsyncClient
from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario
from app.modules.equipamentos import service, xlsx_service
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.equipamentos.part_number import pn_equivalente
from app.modules.equipamentos.schemas import AjusteInventarioCreate, XlsxProcessConfirmItem
from app.shared.core import exceptions as domain_exc
from app.shared.core.tempo import agora_utc, hoje_local, para_local

URL = "/equipamentos"


class Cenario:
    """Aeronaves, P/N e posições com nomes únicos por teste."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.sufixo = uuid.uuid4().hex[:6].upper()

    async def _salvar(self, obj):
        self.db.add(obj)
        await self.db.flush()
        return obj

    async def aeronave(self, letra: str = "A") -> Aeronave:
        nome = f"{letra}{self.sufixo}"
        return await self._salvar(Aeronave(id=uuid.uuid4(), serial_number=nome, matricula=nome, modelo="A-29"))

    async def modelo(self, final: str = "X-01") -> ModeloEquipamento:
        return await self._salvar(ModeloEquipamento(
            id=uuid.uuid4(), part_number=f"{self.sufixo}{final}", nome_generico="RADIO"))

    async def slot(self, modelo: ModeloEquipamento, nome: str = "POS", ativo: bool = True) -> SlotInventario:
        return await self._salvar(SlotInventario(
            id=uuid.uuid4(), nome_posicao=f"{nome}-{self.sufixo}", sistema="CEI",
            modelo_id=modelo.id, posicao_xlsx=f"{nome}{self.sufixo}", ativo=ativo))

    async def item(self, modelo: ModeloEquipamento, sn: str) -> ItemEquipamento:
        return await self._salvar(ItemEquipamento(
            id=uuid.uuid4(), modelo_id=modelo.id, numero_serie=sn, status="ATIVO"))

    async def usuario(self, trigrama: str) -> Usuario:
        return await self._salvar(Usuario(
            id=uuid.uuid4(), nome=trigrama, posto="3S", funcao="MANTENEDOR",
            username=f"{trigrama}{self.sufixo}".lower(), senha_hash="x", trigrama=trigrama))

    async def instalar(self, anv: Aeronave, slot: SlotInventario, sn: str, usuario_id=None, **extra):
        return await service.ajustar_inventario_item(
            self.db, AjusteInventarioCreate(aeronave_id=anv.id, slot_id=slot.id, numero_serie_real=sn, **extra),
            usuario_id)

    async def sn_no_slot(self, anv: Aeronave, slot: SlotInventario) -> str | None:
        return (await self.db.execute(
            select(ItemEquipamento.numero_serie).join(Instalacao, Instalacao.item_id == ItemEquipamento.id)
            .where(Instalacao.aeronave_id == anv.id, Instalacao.slot_id == slot.id, Instalacao.data_remocao.is_(None))
        )).scalar_one_or_none()

    async def carregar(self, anv: Aeronave, *linhas: tuple):
        """Prévia e confirmação com as linhas (P/N, posição, S/N), como faz a tela."""
        wb = Workbook()
        wb.active.append(["-", "PN", "-", "-", "POS", "SN"])
        for pn, posicao, sn in linhas:
            wb.active.append([None, pn, None, None, posicao, sn])
        buf = io.BytesIO()
        wb.save(buf)
        previa = await xlsx_service.obter_previa_xlsx_inventario(self.db, buf.getvalue(), f"{anv.matricula}.xlsx")
        nossos = [i for i in previa.itens if i.nome_posicao.endswith(self.sufixo)]
        itens = [
            XlsxProcessConfirmItem(slot_id=i.slot_id, sn_final=i.sn_encontrado)
            for i in nossos if i.status != "NOT_FOUND"
        ]
        resultado = await xlsx_service.processar_confirmacao_xlsx(self.db, anv.id, itens, None, previa.preview_token)
        return previa, {i.nome_posicao.split("-")[0]: i for i in nossos}, resultado


# ---- P/N equivalente ----

@pytest.mark.parametrize("a, b, esperado", [
    ("MB211E-01", "MB211E-03", True),
    ("qwe-123-asd-01", "QWE-123-ASD-02", True),
    ("DK120", "DK120", True),
    ("QWE-123-ASD-01", "QWE-123-XYZ-01", False),
    ("4455-1000-01", "4456-1000-01", False),
    ("DK120", "DK121", False),
    ("MB211E", "MB211E-01", False),
    ("-01", "-02", False),
])
def test_pn_equivalente_compara_ate_o_ultimo_hifen(a: str, b: str, esperado: bool):
    assert pn_equivalente(a, b) is esperado


# ---- Remoção: autoria e data (LC-43, LC-44) ----

@pytest.mark.asyncio
@pytest.mark.parametrize("como", ["remover", "ajuste", "troca", "transferencia"])
async def test_remocao_preserva_quem_instalou_e_registra_quem_removeu(db: AsyncSession, como: str):
    c = Cenario(db)
    modelo, anv, outra = await c.modelo(), await c.aeronave("A"), await c.aeronave("B")
    slot = await c.slot(modelo)
    instalou, removeu = await c.usuario("INS"), await c.usuario("REM")
    assert (await c.instalar(anv, slot, "100", instalou.id)).sucesso
    inst = (await db.execute(select(Instalacao).where(Instalacao.aeronave_id == anv.id))).scalar_one()

    if como == "remover":
        await service.remover_item(db, inst.id, hoje_local(), removeu.id)
    elif como == "ajuste":
        await c.instalar(anv, slot, "", removeu.id)
    elif como == "troca":
        await c.instalar(anv, slot, "200", removeu.id)
    else:
        await c.instalar(outra, slot, "100", removeu.id, forcar_transferencia=True)
    await db.flush()
    await db.refresh(inst)

    assert inst.data_remocao == hoje_local()
    assert (inst.usuario_id, inst.removido_por_id) == (instalou.id, removeu.id)
    eventos = {
        e["tipo_acao"]: e["usuario_trigrama"]
        for e in await service.listar_historico_recente(db, limit=200) if e["id"] == inst.id
    }
    assert eventos == {"INSTALAÇÃO": "INS", "REMOÇÃO": "REM"}


@pytest.mark.asyncio
async def test_slot_vazio_mostra_quem_removeu(db: AsyncSession):
    c = Cenario(db)
    anv, slot = await c.aeronave(), await c.slot(await c.modelo())
    await c.instalar(anv, slot, "100", (await c.usuario("INS")).id)
    await c.instalar(anv, slot, "", (await c.usuario("REM")).id)
    await db.flush()
    linha = next(i for i in await service.listar_inventario_aeronave(db, anv.id) if i.slot_id == slot.id)
    assert (linha.numero_serie, linha.usuario_trigrama) == (None, "REM")


@pytest.mark.asyncio
async def test_remocao_recusa_data_anterior_e_repeticao(db: AsyncSession):
    c = Cenario(db)
    anv, slot = await c.aeronave(), await c.slot(await c.modelo())
    await c.instalar(anv, slot, "100")
    inst = (await db.execute(select(Instalacao).where(Instalacao.aeronave_id == anv.id))).scalar_one()

    with pytest.raises(domain_exc.ConflitoNegocioError, match="anterior à instalação"):
        await service.remover_item(db, inst.id, hoje_local() - timedelta(days=1))
    assert inst.data_remocao is None

    await service.remover_item(db, inst.id, hoje_local())
    with pytest.raises(domain_exc.ConflitoNegocioError, match="já foi removido"):
        await service.remover_item(db, inst.id, hoje_local() + timedelta(days=3))
    assert inst.data_remocao == hoje_local()


# ---- Instalação: compatibilidade e mensagens (LC-46) ----

@pytest.mark.asyncio
async def test_instalar_item_confere_pn_slot_e_existencia(db: AsyncSession, usuario_id: uuid.UUID):
    c = Cenario(db)
    anv = await c.aeronave()
    modelo, versao_nova, outro = await c.modelo("X-01"), await c.modelo("X-03"), await c.modelo("Y-01")
    slot, inativo = await c.slot(modelo), await c.slot(modelo, "OFF", ativo=False)
    certo, errado = await c.item(versao_nova, "1"), await c.item(outro, "1")
    hoje, nada = hoje_local(), uuid.uuid4()

    async def instalar(item_id, anv_id, slot_id):
        return await service.instalar_item(db, item_id, anv_id, slot_id, hoje, usuario_id)

    with pytest.raises(domain_exc.ConflitoNegocioError, match="P/N incompatível"):
        await instalar(errado.id, anv.id, slot.id)
    with pytest.raises(domain_exc.ConflitoNegocioError, match="inativa"):
        await instalar(certo.id, anv.id, inativo.id)
    with pytest.raises(domain_exc.EntidadeNaoEncontradaError, match="Item"):
        await instalar(nada, anv.id, slot.id)
    with pytest.raises(domain_exc.EntidadeNaoEncontradaError, match="Slot"):
        await instalar(certo.id, anv.id, nada)
    with pytest.raises(domain_exc.EntidadeNaoEncontradaError, match="Aeronave"):
        await instalar(certo.id, nada, slot.id)

    await instalar(certo.id, anv.id, slot.id)
    assert await c.sn_no_slot(anv, slot) == "1"


@pytest.mark.asyncio
async def test_posicao_inativa_recusa_ajuste_mas_pode_ser_esvaziada(db: AsyncSession):
    c = Cenario(db)
    anv, slot = await c.aeronave(), await c.slot(await c.modelo())
    await c.instalar(anv, slot, "100")
    slot.ativo = False
    await db.flush()
    resposta = await c.instalar(anv, slot, "200")
    assert not resposta.sucesso and "inativa" in resposta.mensagem
    assert await c.sn_no_slot(anv, slot) == "100"
    assert (await c.instalar(anv, slot, "")).sucesso
    assert await c.sn_no_slot(anv, slot) is None


# ---- Carga por planilha (LC-04) ----

@pytest.mark.asyncio
async def test_carga_nao_altera_posicao_fora_da_planilha(db: AsyncSession):
    c = Cenario(db)
    anv, modelo = await c.aeronave(), await c.modelo()
    ocupada, vazia, presente = [await c.slot(modelo, n) for n in ("OCUPADA", "VAZIA", "PRESENTE")]
    await c.instalar(anv, ocupada, "REAL1")

    previa, itens, resultado = await c.carregar(anv, (modelo.part_number, presente.posicao_xlsx, "900"))

    for nome in ("OCUPADA", "VAZIA"):
        assert (itens[nome].status, itens[nome].sn_encontrado) == ("NOT_FOUND", None)
    assert (resultado.itens_atualizados, resultado.erros, resultado.detalhes) == (1, [], [])
    assert await c.sn_no_slot(anv, ocupada) == "REAL1"
    assert await c.sn_no_slot(anv, vazia) is None
    assert await c.sn_no_slot(anv, presente) == "900"

    # Uma tela antiga, que ainda mandasse a posição, é recusada pelo servidor.
    with pytest.raises(domain_exc.ConflitoNegocioError):
        await xlsx_service.processar_confirmacao_xlsx(
            db, anv.id, [XlsxProcessConfirmItem(slot_id=ocupada.id, sn_final="1")], None, previa.preview_token)


@pytest.mark.asyncio
async def test_carga_aceita_final_de_pn_diferente_na_mesma_posicao(db: AsyncSession):
    c = Cenario(db)
    anv, modelo = await c.aeronave(), await c.modelo("X-01")
    dvr, exata, dupla, longe = [await c.slot(modelo, n) for n in ("DVR", "EXATA", "DUPLA", "LONGE")]
    base = modelo.part_number.removesuffix("01")

    _, itens, resultado = await c.carregar(
        anv,
        (f"{base}03", dvr.posicao_xlsx, "5120"),
        (f"{base}01", exata.posicao_xlsx, "1"), (f"{base}03", exata.posicao_xlsx, "3"),
        (f"{base}02", dupla.posicao_xlsx, "2"), (f"{base}03", dupla.posicao_xlsx, "3"),
        (f"{base}03", "OUTRA", "9"),
    )

    assert itens["DVR"].status == "OK" and f"{base}03" in itens["DVR"].status_msg
    assert itens["DUPLA"].status == itens["LONGE"].status == "NOT_FOUND"
    assert resultado.itens_atualizados == 2
    assert await c.sn_no_slot(anv, dvr) == "5120"
    assert await c.sn_no_slot(anv, exata) == "1"


@pytest.mark.asyncio
async def test_carga_troca_posicoes_na_aeronave_mas_nao_tira_de_outra(db: AsyncSession):
    c = Cenario(db)
    anv, outra, modelo = await c.aeronave("A"), await c.aeronave("B"), await c.modelo()
    s1, s2, s3 = [await c.slot(modelo, n) for n in ("MDP1", "MDP2", "MDP3")]
    await c.instalar(anv, s1, "310")
    await c.instalar(anv, s2, "311")
    await c.instalar(outra, s3, "500")
    pn = modelo.part_number

    _, _, resultado = await c.carregar(
        anv, (pn, s1.posicao_xlsx, "311"), (pn, s2.posicao_xlsx, "310"), (pn, s3.posicao_xlsx, "500"))

    assert await c.sn_no_slot(anv, s1) == "311"
    assert await c.sn_no_slot(anv, s2) == "310"
    assert await c.sn_no_slot(anv, s3) is None
    assert await c.sn_no_slot(outra, s3) == "500"
    assert resultado.itens_atualizados == 2
    assert len(resultado.detalhes) == 1
    assert resultado.detalhes[0].startswith(s3.nome_posicao) and outra.matricula in resultado.detalhes[0]


@pytest.mark.asyncio
async def test_carga_move_peca_de_posicao_que_a_planilha_esvazia(db: AsyncSession):
    c = Cenario(db)
    anv, modelo = await c.aeronave(), await c.modelo()
    s1, s2 = await c.slot(modelo, "P1"), await c.slot(modelo, "P2")
    await c.instalar(anv, s1, "5")
    pn = modelo.part_number
    _, _, resultado = await c.carregar(anv, (pn, s1.posicao_xlsx, "-"), (pn, s2.posicao_xlsx, "5"))
    assert (resultado.itens_atualizados, resultado.erros, resultado.detalhes) == (2, [], [])
    assert [await c.sn_no_slot(anv, s) for s in (s1, s2)] == [None, "5"]


@pytest.mark.asyncio
async def test_carga_avisa_sn_repetido_e_esvazia_posicao_sem_sn(db: AsyncSession):
    c = Cenario(db)
    anv, modelo = await c.aeronave(), await c.modelo()
    s1, s2, s3 = [await c.slot(modelo, n) for n in ("P1", "P2", "P3")]
    await c.instalar(anv, s3, "77")
    pn = modelo.part_number
    _, itens, resultado = await c.carregar(
        anv, (pn, s1.posicao_xlsx, "5"), (pn, s2.posicao_xlsx, "5"), (pn, s3.posicao_xlsx, "-"))
    assert itens["P3"].status == "REMOVED"
    assert await c.sn_no_slot(anv, s3) is None
    assert [await c.sn_no_slot(anv, s) for s in (s1, s2)].count("5") == 1
    assert len(resultado.detalhes) == 1 and "repete o S/N 5" in resultado.detalhes[0]


@pytest.mark.asyncio
async def test_horario_do_inventario_sai_com_o_fuso_da_unidade(
    client: AsyncClient, db: AsyncSession, usuario_e_token: dict,
):
    c = Cenario(db)
    anv, slot = await c.aeronave(), await c.slot(await c.modelo())
    await c.instalar(anv, slot, "H1")
    await db.commit()
    h = usuario_e_token["headers"]
    inventario = (await client.get(f"{URL}/inventario/{anv.id}", headers=h)).json()
    historico = (await client.get(f"{URL}/inventario/historico?limit=200", headers=h)).json()
    textos = [
        next(i for i in inventario if i["slot_id"] == str(slot.id))["data_atualizacao"],
        next(i for i in historico if i["aeronave_matricula"] == anv.matricula)["created_at"],
    ]
    for texto in textos:
        hora = datetime.fromisoformat(texto)
        assert hora.utcoffset() == para_local(agora_utc()).utcoffset()
        assert abs(agora_utc() - hora) < timedelta(minutes=2)


# ---- Rotas: Mantenedor (LC-108) e entradas inválidas (LC-50) ----

@pytest.mark.asyncio
async def test_mantenedor_ajusta_mas_nao_tira_item_de_outra_aeronave(
    client: AsyncClient, db: AsyncSession, usuario_mantenedor_e_token: dict, usuario_e_token: dict,
):
    c = Cenario(db)
    anv, outra, modelo = await c.aeronave("A"), await c.aeronave("B"), await c.modelo()
    s1, s2 = await c.slot(modelo, "P1"), await c.slot(modelo, "P2")
    await db.commit()

    # IDs guardados já: a recusa 403 desfaz a transação e expira os objetos.
    matricula, modelo_id = anv.matricula, modelo.id
    anv, outra, s1, s2 = (str(o.id) for o in (anv, outra, s1, s2))

    async def ajustar(quem: dict, anv: str, slot: str, sn: str, forcar: bool = False) -> dict:
        r = await client.post(f"{URL}/inventario/ajuste", headers=quem["headers"], json={
            "aeronave_id": anv, "slot_id": slot,
            "numero_serie_real": sn, "forcar_transferencia": forcar})
        assert r.status_code == 200, r.text
        return r.json()

    man = usuario_mantenedor_e_token
    assert (await ajustar(man, anv, s1, "100"))["sucesso"]
    # Na mesma aeronave ele confirma a mudança de posição.
    assert (await ajustar(man, anv, s2, "100"))["requer_confirmacao"]
    assert (await ajustar(man, anv, s2, "100", forcar=True))["sucesso"]
    # Entre aeronaves, nem com a confirmação forçada.
    recusa = await ajustar(man, outra, s1, "100", forcar=True)
    assert not recusa["sucesso"] and not recusa["requer_confirmacao"]
    assert "Encarregado" in recusa["mensagem"] and matricula in recusa["mensagem"]
    item = (await db.execute(select(ItemEquipamento).where(ItemEquipamento.modelo_id == modelo_id))).scalar_one()
    r = await client.post(f"{URL}/itens/{item.id}/instalar", headers=man["headers"],
                          json={"aeronave_id": outra, "slot_id": s1})
    assert r.status_code == 403
    assert (await ajustar(usuario_e_token, outra, s1, "100", forcar=True))["sucesso"]


@pytest.mark.asyncio
async def test_textos_vazios_recusados_e_opcionais_podem_ser_limpos(
    client: AsyncClient, db: AsyncSession, usuario_e_token: dict,
):
    c = Cenario(db)
    modelo = await c.modelo()
    slot = await c.slot(modelo)
    slot.descricao, slot.ordem_exibicao = "texto", 3
    await db.commit()
    h = usuario_e_token["headers"]

    novo_slot = {"nome_posicao": "N", "sistema": "S", "posicao_xlsx": "P", "modelo_id": str(modelo.id)}
    for campo in ("nome_posicao", "sistema", "posicao_xlsx"):
        assert (await client.post(f"{URL}/slots/", headers=h, json={**novo_slot, campo: "  "})).status_code == 422
        for valor in ("  ", None):
            r = await client.patch(f"{URL}/slots/{slot.id}", headers=h, json={campo: valor})
            assert r.status_code == 422, (campo, valor)
    assert (await client.post(f"{URL}/", headers=h, json={"part_number": " ", "nome_generico": "X"})).status_code == 422
    for sn in (" ", f"XXXXXXX-{slot.nome_posicao}"):
        r = await client.post(f"{URL}/itens/", headers=h, json={"modelo_id": str(modelo.id), "numero_serie": sn})
        assert r.status_code == 422

    r = await client.patch(f"{URL}/slots/{slot.id}", headers=h, json={"descricao": None, "ordem_exibicao": None})
    assert r.status_code == 200, r.text
    assert (r.json()["descricao"], r.json()["ordem_exibicao"]) == (None, None)
    assert r.json()["nome_posicao"] == slot.nome_posicao


@pytest.mark.asyncio
async def test_historico_tem_teto_e_item_de_pn_inexistente_da_404(client: AsyncClient, usuario_e_token: dict):
    h = usuario_e_token["headers"]
    for limite, esperado in ((200, 200), (201, 422), (0, 422)):
        r = await client.get(f"{URL}/inventario/historico?limit={limite}", headers=h)
        assert r.status_code == esperado
    r = await client.post(f"{URL}/itens/", headers=h, json={"modelo_id": str(uuid.uuid4()), "numero_serie": "1"})
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_slots_vazios_do_dashboard_ignora_posicao_inativa(db: AsyncSession):
    from app.modules.dashboard.service import get_frota_agregada

    c = Cenario(db)
    anv, modelo = await c.aeronave(), await c.modelo()
    s1 = await c.slot(modelo, "P1")
    await c.slot(modelo, "P2")

    async def vazios() -> int:
        return next(a.slots_vazios for a in await get_frota_agregada(db) if a.aeronave_id == str(anv.id))

    antes = await vazios()
    await c.instalar(anv, s1, "1")
    await db.flush()
    assert await vazios() == antes - 1
    s1.ativo = False
    await db.flush()
    # Sai do total e das ocupadas: continua faltando o mesmo número de itens.
    assert await vazios() == antes - 1
