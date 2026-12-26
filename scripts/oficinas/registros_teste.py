"""
Contas e registros fictícios das duas oficinas, para o banco de teste e para os testes no
navegador. Nada aqui é gravado no banco em uso.
"""

import uuid
from datetime import date, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario, UsuarioConsulta, UsuarioOficina
from app.modules.auth.security import hash_senha
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.inspecoes import service as inspecoes
from app.modules.inspecoes.models import TarefaCatalogo, TarefaTemplate, TipoInspecao
from app.modules.inspecoes.schemas import InspecaoCreate
from app.modules.oficinas.models import Oficina
from app.modules.panes import service as panes
from app.modules.panes.models import SistemaAta
from app.modules.panes.schemas import PaneCreate
from app.modules.pedidos.models import Pedido
from app.modules.vencimentos.models import ControleVencimento, EquipamentoControle, TipoControle
from app.shared.core.enums import Janela
from app.shared.core.escopo import Escopo
from app.shared.core.tempo import hoje_local

TODAS = tuple(j.value for j in Janela)

# A especialidade de quem trabalha em cada oficina
ESPECIALIDADES = {"ELT": "BET", "ELE": "BEI"}

# usuário, nome, trigrama, perfil, onde atua, o que só consulta
CONTAS = (
    ("t.mant.bet", "TESTE Mantenedor ELT", "TMB", "MANTENEDOR", ("ELT",), ()),
    ("t.mant.bei", "TESTE Mantenedor ELE", "TMI", "MANTENEDOR", ("ELE",), ()),
    ("t.consulta", "TESTE Mantenedor ELT com consulta", "TMC", "MANTENEDOR", ("ELT",), tuple(("ELE", j) for j in TODAS)),
    ("t.inspetor", "TESTE Inspetor das duas", "TIN", "INSPETOR", ("ELT", "ELE"), ()),
    ("t.enc", "TESTE Encarregado das duas", "TEN", "ENCARREGADO", ("ELT", "ELE"), ()),
    ("t.enc.bei", "TESTE Encarregado ELE", "TEI", "ENCARREGADO", ("ELE",), ()),
    ("t.admin", "TESTE Administrador", "TAD", "ADMINISTRADOR", ("ELT",), ()),
)


async def criar_contas(db: AsyncSession, senha: str) -> dict[str, Usuario]:
    contas = {}
    for username, nome, trigrama, funcao, atua, consultas in CONTAS:
        usuario = await db.scalar(select(Usuario).where(Usuario.username == username))
        if usuario is None:
            usuario = Usuario(
                username=username, nome=nome, trigrama=trigrama, posto="Sgt", funcao=funcao,
                especialidade=ESPECIALIDADES[atua[0]], senha_hash=hash_senha(senha),
                vinculos_oficina=[UsuarioOficina(oficina=o) for o in atua],
                vinculos_consulta=[UsuarioConsulta(oficina=o, janela=j) for o, j in consultas],
            )
            db.add(usuario)
        contas[username] = usuario
    await db.flush()
    return contas


async def criar_panes(db: AsyncSession, contas: dict[str, Usuario], aeronave: Aeronave) -> None:
    """Uma de cada oficina e uma em conjunto. O texto diz de quem é, para achar vazamento."""
    atas = {s.codigo: s.id for s in await db.scalars(select(SistemaAta))}
    for conta, oficina, conjunto, ata, descricao in (
        ("t.mant.bet", "ELT", [], "23", "TESTE-ELT: rádio sem áudio"),
        ("t.mant.bei", "ELE", [], "33", "TESTE-ELE: luz de navegação apagada"),
        ("t.mant.bei", "ELE", ["ELT"], "31", "TESTE-CONJUNTO: tela da nacele traseira apaga"),
    ):
        await panes.criar_pane(
            db,
            PaneCreate(
                aeronave_id=aeronave.id, sistema_ata_id=atas.get(ata), descricao=descricao,
                oficina=oficina, em_conjunto_com=conjunto,
            ),
            contas[conta].id,
            Escopo.montar(["ELT", "ELE"], atua=[oficina]),
        )


async def criar_equipamentos(db: AsyncSession, aeronave: Aeronave, autor: Usuario | None = None) -> None:
    """
    Um P/N de cada oficina com posição, item instalado e controle: o da ELE vence em 10 dias.
    Com `autor`, a instalação aparece na Ciência; sem ele, é tratada como carga inicial.
    """
    tipo = TipoControle(id=uuid.uuid4(), nome="TESTE", descricao="Controle fictício")
    db.add(tipo)
    for oficina, nome, dias in (("ELT", "RADIO", 200), ("ELE", "FAROL", 10)):
        modelo = ModeloEquipamento(
            id=uuid.uuid4(), part_number=f"TESTE-{oficina}-01", nome_generico=f"TESTE-{oficina} {nome}", oficina=oficina)
        item = ItemEquipamento(id=uuid.uuid4(), modelo_id=modelo.id, numero_serie=f"SN-{oficina}", status="ATIVO")
        slot = SlotInventario(
            id=uuid.uuid4(), nome_posicao=f"TESTE-{oficina}", sistema="T", posicao_xlsx="T1", modelo_id=modelo.id)
        db.add(modelo)
        await db.flush()
        db.add_all([item, slot, EquipamentoControle(modelo_id=modelo.id, tipo_controle_id=tipo.id, periodicidade_meses=12)])
        await db.flush()
        db.add_all([
            Instalacao(
                item_id=item.id, slot_id=slot.id, aeronave_id=aeronave.id, data_instalacao=date(2026, 1, 1),
                usuario_id=autor.id if autor else None),
            ControleVencimento(
                item_id=item.id, tipo_controle_id=tipo.id, status="OK", data_ultima_exec=date(2026, 1, 1),
                data_vencimento=hoje_local() + timedelta(days=dias)),
        ])
    await db.flush()


async def criar_inspecao(db: AsyncSession, contas: dict[str, Usuario], aeronave: Aeronave) -> None:
    """Uma inspeção das duas, com dois cartões da ELT (um opcional) e um da ELE."""
    tipo = TipoInspecao(codigo="TESTE", nome="Inspeção fictícia", duracao_dias=10, tarefas_template=[
        TarefaTemplate(ordem=n, obrigatoria=obrigatoria, tarefa_catalogo=TarefaCatalogo(titulo=titulo, oficina=oficina))
        for n, (oficina, titulo, obrigatoria) in enumerate((
            ("ELT", "TESTE-ELT: teste do rádio", True), ("ELE", "TESTE-ELE: carga da bateria", True),
            ("ELT", "TESTE-ELT: limpeza da antena", False)), start=1)
    ])
    db.add(tipo)
    await db.flush()
    await inspecoes.abrir_inspecao(
        db, InspecaoCreate(aeronave_id=aeronave.id, tipos_inspecao_ids=[tipo.id], oficinas=["ELT", "ELE"]),
        contas["t.enc"].id, Escopo.montar(["ELT", "ELE"], atua=["ELT", "ELE"]),
    )


def criar_pedidos(db: AsyncSession, contas: dict[str, Usuario], aeronave: Aeronave) -> None:
    """Um de cada oficina e um sem oficina, que é das duas."""
    db.add_all(
        Pedido(
            numero_pedido=f"TESTE-{oficina or 'LIVRE'}", aeronave_id=aeronave.id, part_number=pn, nomenclatura=nome,
            oficina=oficina, solicitante_id=contas["t.enc"].id)
        for oficina, pn, nome in (
            ("ELT", "TESTE-ELT-01", "RADIO"), ("ELE", "TESTE-ELE-01", "FAROL"), (None, "ABRAC-10", "ABRACADEIRA"))
    )


async def preparar(db: AsyncSession, senha: str) -> None:
    """Ativa a Elétrica e cria as contas e os registros fictícios."""
    await db.execute(update(Oficina).where(Oficina.sigla == "ELE").values(ativa=True))
    contas = await criar_contas(db, senha)
    aeronaves = (await db.scalars(select(Aeronave).order_by(Aeronave.matricula).limit(2))).all()
    if aeronaves:
        await criar_panes(db, contas, aeronaves[0])
        await criar_equipamentos(db, aeronaves[0], contas["t.enc"])
        criar_pedidos(db, contas, aeronaves[0])
        # A inspeção muda a situação da aeronave: fica em outra, se houver.
        await criar_inspecao(db, contas, aeronaves[-1])
