"""
Carga das planilhas no banco, dentro da transação de quem chama e sem commit.

O ensaio e a gravação usam este mesmo código: o programa chama `carregar`, desfaz, mostra
o resultado e, com a confirmação, chama de novo e grava. Repetir a carga não duplica nada:
o que já está no sistema com os mesmos dados é contado e fica como está. Dado diferente
do que o sistema tem é erro, porque quem decide qual vale é uma pessoa.
"""

import uuid
from collections import Counter
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import app.bootstrap.main  # noqa: F401  registra todos os modelos
from app.modules.aeronaves.models import Aeronave
from app.modules.auth.models import Usuario, UsuarioOficina
from app.modules.encarregado.service import registrar_ciencias
from app.modules.equipamentos import service as equipamentos
from app.modules.equipamentos.models import Instalacao, ItemEquipamento, ModeloEquipamento, SlotInventario
from app.modules.equipamentos.schemas import (
    ItemEquipamentoCreate, ModeloEquipamentoCreate, ModeloEquipamentoUpdate, SlotInventarioCreate,
)
from app.modules.oficinas.models import Oficina
from app.modules.panes import service as panes
from app.modules.panes.models import Pane, SistemaAta
from app.modules.vencimentos import service as vencimentos
from app.modules.vencimentos.models import (
    ControleVencimento, EquipamentoControle, ExecucaoVencimentoHistorico, TipoControle,
)
from app.modules.vencimentos.schemas import TipoControleCreate
from app.shared.core.enums import CategoriaCiencia, EventoCiencia, StatusVencimento
from app.shared.core.escopo import Escopo
from app.shared.core.exceptions import SAA29BaseException
from app.shared.core.tempo import hoje_local, para_local
from scripts.oficinas.planilhas_carga import ESTOQUE, HORAS, MESES, SEM_ATA, CargaError, Planilha, onde

ORIGEM = "Carga inicial."


@dataclass
class Resultado:
    oficina: str
    ativa: bool
    novos: Counter = field(default_factory=Counter)
    existentes: Counter = field(default_factory=Counter)
    erros: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)
    na_planilha: Counter = field(default_factory=Counter)  # o que não é carregado, e fica lá
    situacoes: Counter = field(default_factory=Counter)
    vencidos: list[str] = field(default_factory=list)


async def carregar(
    db: AsyncSession, planilhas: list[Planilha], autor: Usuario, transferir: frozenset[str] = frozenset()
) -> Resultado:
    """`transferir`: P/N que hoje são de outra oficina e passam para a da planilha, com tudo o que é deles."""
    siglas = {p.oficina for p in planilhas}
    if len(siglas) != 1:
        raise CargaError(f"As planilhas são de oficinas diferentes: {', '.join(sorted(siglas))}.")
    if len({p.de_panes for p in planilhas}) != len(planilhas):
        raise CargaError("São duas planilhas do mesmo modelo. Carregue uma por vez.")
    oficina = await db.get(Oficina, siglas.pop())
    if oficina is None:
        raise CargaError(f"A oficina {planilhas[0].oficina} não existe no sistema.")

    resultado = Resultado(oficina.sigla, oficina.ativa)
    for planilha in planilhas:
        resultado.erros += planilha.erros
        resultado.avisos += planilha.avisos
    if resultado.erros:  # o banco só confere planilha já coerente
        return resultado

    carga = _Carga(db, oficina.sigla, autor, resultado, transferir)
    await carga.preparar()
    for planilha in sorted(planilhas, key=lambda p: p.de_panes):
        await (carga.panes(planilha) if planilha.de_panes else carga.inventario(planilha))
    await registrar_ciencias(db, carga.ciencias, autor.id)
    await db.flush()
    return resultado


class _Carga:
    def __init__(
        self, db: AsyncSession, sigla: str, autor: Usuario, resultado: Resultado, transferir: frozenset[str]
    ) -> None:
        self.db, self.sigla, self.autor, self.r, self.transferir = db, sigla, autor, resultado, transferir
        # A oficina pode ainda estar inativa: a carga vem antes da ativação.
        self.escopo = Escopo(ativas=(sigla,), atua=(sigla,))
        self.ciencias: list[tuple[CategoriaCiencia, EventoCiencia, str]] = []

    async def preparar(self) -> None:
        self.aeronaves = {a.matricula.upper(): a.id for a in await self.db.scalars(select(Aeronave))}
        # Trigrama só vale dentro da oficina: na outra pode haver alguém com o mesmo.
        contas = await self.db.scalars(
            select(Usuario).join(UsuarioOficina, UsuarioOficina.usuario_id == Usuario.id)
            .where(UsuarioOficina.oficina == self.sigla, Usuario.trigrama.is_not(None))
        )
        self.contas = {u.trigrama.upper(): u for u in contas}

    def _erro(self, aba: str, linha, mensagem: str) -> None:
        self.r.erros.append(f"{onde(aba, linha)}: {mensagem}")

    def _conta(self, quem: str | None) -> Usuario | None:
        return self.contas.get(quem.upper()) if quem else None

    # --- Inventário e controles ---

    async def inventario(self, p: Planilha) -> None:
        por_meses = [c for c in p.abas["CONTROLES"] if c.conta == MESES]
        self.r.na_planilha["controles por horas de voo"] = sum(c.conta == HORAS for c in p.abas["CONTROLES"])
        self.r.na_planilha["observações de S/N"] = sum(bool(i.observacao) for i in p.abas["INVENTÁRIO"])
        self.r.na_planilha["pessoas do efetivo"] = len(p.abas["EFETIVO"])

        await self._modelos(p.abas["EQUIPAMENTOS"])
        await self._tipos(p.abas["TIPOS"], usados={c.tipo for c in por_meses})
        await self._intervalos(por_meses)  # antes dos itens, que já nascem com os controles do P/N
        await self._posicoes(p.abas["POSIÇÕES"])
        await self._itens(p.abas["INVENTÁRIO"])
        await self._execucoes(por_meses)
        await self._sem_data(p.abas["INVENTÁRIO"])

    async def _modelos(self, linhas) -> None:
        atuais = {m.part_number: m for m in await self.db.scalars(select(ModeloEquipamento))}
        self.modelos: dict[str, ModeloEquipamento] = {}
        for ln in linhas:
            modelo = atuais.get(ln.pn)
            if modelo is None:
                modelo = await equipamentos.criar_modelo(
                    self.db,
                    ModeloEquipamentoCreate(
                        part_number=ln.pn, nome_generico=ln.nome, descricao=ln.descricao, oficina=self.sigla
                    ),
                    self.escopo, self.autor.id,
                )
                self.r.novos["P/N"] += 1
            elif modelo.oficina != self.sigla:
                if ln.pn not in self.transferir:
                    self._erro(
                        "EQUIPAMENTOS", ln,
                        f"no sistema, o P/N {ln.pn} é da {modelo.oficina}. Se ele passou para a {self.sigla}, "
                        f"use --transferir {ln.pn}. Senão, tire-o da planilha.",
                    )
                    continue
                _, juntos = await equipamentos.atualizar_modelo(
                    self.db, modelo.id, ModeloEquipamentoUpdate(oficina=self.sigla), self.escopo, self.autor.id
                )
                self.r.novos["P/N que mudam de oficina"] += 1 + len(juntos)
                if juntos:
                    self.r.avisos.append(
                        f"{onde('EQUIPAMENTOS', ln)}: os equivalentes do P/N {ln.pn} mudam de oficina com ele: "
                        f"{', '.join(juntos)}."
                    )
            else:
                self.r.existentes["P/N"] += 1
                if modelo.nome_generico.casefold() != ln.nome.casefold():
                    self.r.avisos.append(
                        f"{onde('EQUIPAMENTOS', ln)}: no sistema, o P/N {ln.pn} se chama "
                        f"{modelo.nome_generico}. O nome continua."
                    )
            self.modelos[ln.pn] = modelo

    async def _tipos(self, linhas, usados: set[str]) -> None:
        self.tipos = {t.nome: t for t in await self.db.scalars(select(TipoControle))}
        for ln in linhas:
            if ln.sigla not in usados:
                continue  # os cinco que já vêm no modelo, por exemplo
            tipo = self.tipos.get(ln.sigla)
            if tipo is None:
                self.tipos[ln.sigla] = await vencimentos.criar_tipo_controle(
                    self.db, TipoControleCreate(nome=ln.sigla, descricao=ln.nome, dias_aviso=ln.aviso)
                )
                self.r.novos["tipos de controle"] += 1
                continue
            self.r.existentes["tipos de controle"] += 1
            if tipo.dias_aviso != ln.aviso:
                self.r.avisos.append(
                    f"{onde('TIPOS', ln)}: {ln.sigla} avisa {tipo.dias_aviso} dias antes no sistema, e a planilha pede "
                    f"{ln.aviso}. O aviso vale para todas as oficinas: mude em Configurações, se for o caso."
                )

    async def _intervalos(self, controles) -> None:
        atuais = {
            (e.modelo_id, e.tipo_controle_id): e.periodicidade_meses
            for e in await self.db.scalars(select(EquipamentoControle))
        }
        for c in controles:
            modelo, tipo = self.modelos.get(c.pn), self.tipos.get(c.tipo)
            if modelo is None:
                continue
            meses = atuais.get((modelo.id, tipo.id))
            if meses is None:
                await vencimentos.associar_controle_a_equipamento(
                    self.db, modelo.id, tipo.id, c.intervalo, self.autor.id
                )
                atuais[modelo.id, tipo.id] = c.intervalo
                self.r.novos["controles por P/N"] += 1
            elif meses != c.intervalo:
                self._erro(
                    "CONTROLES", c, f"no sistema, o controle {c.tipo} do P/N {c.pn} é de {meses} meses, e não {c.intervalo}."
                )

    async def _posicoes(self, linhas) -> None:
        # A mesma chave do banco, sem diferenciar maiúsculas.
        atuais = {
            (s.nome_posicao.casefold(), s.sistema.upper()): s for s in await self.db.scalars(select(SlotInventario))
        }
        locais = {sistema for _, sistema in atuais}
        pn_do_modelo = {m.id: pn for pn, m in self.modelos.items()}
        self.posicoes: dict[str, SlotInventario] = {}
        codigos: dict[tuple[str, str], int] = {}
        for ln in linhas:
            modelo = self.modelos.get(ln.pn)
            if modelo is None:
                continue
            if ln.local not in locais:
                locais.add(ln.local)
                self.r.avisos.append(f"{onde('POSIÇÕES', ln)}: o local {ln.local} ainda não existe no sistema.")
            if (repetida := codigos.setdefault((ln.pn, ln.siloms), ln.linha)) != ln.linha:
                self.r.avisos.append(
                    f"{onde('POSIÇÕES', ln)}: mesmo P/N e mesmo código do SILOMS da linha {repetida}. "
                    "A conferência com o SILOMS não vai distinguir as duas."
                )
            slot = atuais.get((ln.nome.casefold(), ln.local))
            if slot is None:
                slot = await equipamentos.criar_slot(
                    self.db,
                    SlotInventarioCreate(
                        nome_posicao=ln.nome, sistema=ln.local, posicao_xlsx=ln.siloms, modelo_id=modelo.id,
                        descricao=ln.observacao,
                    ),
                    self.autor.id,
                )
                self.r.novos["posições"] += 1
            elif pn_do_modelo.get(slot.modelo_id) != ln.pn or slot.posicao_xlsx.upper() != ln.siloms or not slot.ativo:
                self._erro(
                    "POSIÇÕES", ln,
                    f"já existe a posição {ln.nome} em {ln.local}, com outro P/N, outro código do SILOMS ou desativada.",
                )
                continue
            else:
                self.r.existentes["posições"] += 1
            self.posicoes[ln.nome.casefold()] = slot

    async def _itens(self, linhas) -> None:
        atuais = {(i.modelo_id, i.numero_serie): i for i in await self.db.scalars(select(ItemEquipamento))}
        instalados: dict[uuid.UUID, tuple] = {}
        ocupadas: dict[tuple, uuid.UUID] = {}
        for i in await self.db.scalars(select(Instalacao).where(Instalacao.data_remocao.is_(None))):
            instalados[i.item_id] = (i.aeronave_id, i.slot_id)
            ocupadas[i.aeronave_id, i.slot_id] = i.item_id
        self.itens: dict[tuple[str, str], ItemEquipamento] = {}

        for ln in linhas:
            modelo = self.modelos.get(ln.pn)
            if modelo is None:
                continue
            item = atuais.get((modelo.id, ln.sn))
            if item is None:
                try:
                    item = await equipamentos.criar_item_com_heranca(
                        self.db, ItemEquipamentoCreate(modelo_id=modelo.id, numero_serie=ln.sn), self.autor.id
                    )
                except ValueError:  # número provisório do sistema antigo, recusado pelo schema
                    self._erro("INVENTÁRIO", ln, f"o S/N {ln.sn} não é um número de série real.")
                    continue
                self.r.novos["S/N"] += 1
            else:
                self.r.existentes["S/N"] += 1
            self.itens[ln.pn, ln.sn] = item

            lugar = instalados.get(item.id)
            if ln.aeronave == ESTOQUE:
                if lugar:
                    self._erro("INVENTÁRIO", ln, f"no sistema, o S/N {ln.sn} está instalado em uma aeronave.")
                continue
            aeronave, slot = self.aeronaves.get(ln.aeronave), self.posicoes.get(ln.posicao.casefold())
            if aeronave is None:
                self._erro("INVENTÁRIO", ln, f"a aeronave {ln.aeronave} não existe no sistema.")
                continue
            if slot is None:
                continue
            if lugar == (aeronave, slot.id):
                self.r.existentes["instalações"] += 1
            elif lugar:
                self._erro("INVENTÁRIO", ln, f"no sistema, o S/N {ln.sn} está em outra posição.")
            elif (aeronave, slot.id) in ocupadas:
                self._erro("INVENTÁRIO", ln, f"no sistema, a posição {ln.posicao} da {ln.aeronave} já tem outro S/N.")
            else:
                # Sem autor, a instalação não vai para a Ciência: já está no SILOMS.
                await equipamentos.instalar_item(
                    self.db, item.id, aeronave, slot.id, ln.instalacao or hoje_local(), None, self.escopo
                )
                ocupadas[aeronave, slot.id] = item.id
                self.r.novos["instalações"] += 1

    async def _controles_dos_itens(self) -> dict[tuple, ControleVencimento]:
        linhas = await self.db.scalars(
            select(ControleVencimento).join(ItemEquipamento).join(ModeloEquipamento)
            .where(ModeloEquipamento.oficina == self.sigla)
        )
        return {(c.item_id, c.tipo_controle_id): c for c in linhas}

    async def _execucoes(self, linhas) -> None:
        controles = await self._controles_dos_itens()
        for ln in linhas:
            item = self.itens.get((ln.pn, ln.sn))
            controle = item and controles.get((item.id, self.tipos[ln.tipo].id))
            if controle is None:
                continue  # a causa já foi apontada na linha do item ou do intervalo
            if controle.data_ultima_exec == ln.execucao:
                self.r.existentes["execuções"] += 1
                continue
            if controle.data_ultima_exec:
                self._erro(
                    "CONTROLES", ln,
                    f"no sistema, a última execução do {ln.tipo} é de {controle.data_ultima_exec:%d/%m/%Y}, "
                    f"e a planilha diz {ln.execucao:%d/%m/%Y}.",
                )
                continue
            conta = self._conta(ln.quem)
            partes = [ORIGEM, f"Executado por {ln.quem}." if ln.quem and not conta else None, ln.observacao]
            try:
                await vencimentos.registrar_execucao(
                    self.db, controle.id, ln.execucao, conta.id if conta else None, self.escopo,
                    " ".join(parte for parte in partes if parte),
                )
            except SAA29BaseException as exc:
                self._erro("CONTROLES", ln, str(exc.detail))
                continue
            self.r.novos["execuções"] += 1
            self._anotar_prazo(ln, controle)
            historico = await self.db.scalar(
                select(ExecucaoVencimentoHistorico.id).where(ExecucaoVencimentoHistorico.controle_id == controle.id)
            )
            self.ciencias.append((CategoriaCiencia.VENCIMENTOS, EventoCiencia.EXECUCAO, historico.hex))

    def _anotar_prazo(self, ln, controle: ControleVencimento) -> None:
        """Totais para comparar com o controle que a oficina usa hoje."""
        self.r.situacoes[controle.status] += 1
        if controle.status == StatusVencimento.VENCIDO.value:
            self.r.vencidos.append(f"{ln.pn}, S/N {ln.sn}: {ln.tipo} venceu em {controle.data_vencimento:%d/%m/%Y}")

    async def _sem_data(self, linhas) -> None:
        """O intervalo é do P/N: um S/N sem linha em CONTROLES também passa a ser cobrado."""
        nomes = {t.id: t.nome for t in self.tipos.values()}
        por_item: dict[uuid.UUID, list[str]] = {}
        for (item_id, tipo_id), controle in (await self._controles_dos_itens()).items():
            if controle.data_ultima_exec is None:
                por_item.setdefault(item_id, []).append(nomes[tipo_id])
        for ln in linhas:
            item = self.itens.get((ln.pn, ln.sn))
            for tipo in sorted(por_item.get(item.id, [])) if item else []:
                self.r.avisos.append(
                    f"{onde('INVENTÁRIO', ln)}: o S/N {ln.sn} não tem data do controle {tipo}, "
                    "que outros do mesmo P/N têm. Entra como vencido."
                )

    # --- Panes antigas ---

    async def panes(self, p: Planilha) -> None:
        atas = {s.codigo: s.id for s in await self.db.scalars(select(SistemaAta))}
        ja_estao = {
            (aeronave, para_local(abertura).date(), descricao.casefold())
            for aeronave, abertura, descricao in await self.db.execute(
                select(Pane.aeronave_id, Pane.data_abertura, Pane.descricao).where(Pane.oficina_origem == self.sigla)
            )
        }
        for ln in sorted(p.abas["PANES"], key=lambda ln: (ln.abertura, ln.linha)):
            aeronave, ata = self.aeronaves.get(ln.aeronave), ln.ata.split("-")[0].strip()
            if aeronave is None:
                self._erro("PANES", ln, f"a aeronave {ln.aeronave} não existe no sistema.")
            if ln.ata.upper() != SEM_ATA and ata not in atas:
                self._erro("PANES", ln, f"o capítulo {ln.ata} não existe no sistema.")
            if self.r.erros:
                continue
            if (aeronave, ln.abertura, ln.descricao.casefold()) in ja_estao:
                self.r.existentes["panes"] += 1
                continue
            conta = self._conta(ln.quem)
            notas = [ln.observacao, f"Resolvida por {ln.quem}." if ln.quem and not conta else None, ORIGEM]
            pane_id = await panes.registrar_pane_antiga(
                self.db,
                oficina=self.sigla, aeronave_id=aeronave, sistema_ata_id=atas.get(ata), descricao=ln.descricao,
                abertura=ln.abertura, conclusao=ln.conclusao, solucao=ln.solucao,
                comentarios="\n".join(nota for nota in notas if nota),
                criado_por_id=self.autor.id, resolveu=conta,
            )
            self.ciencias.append((CategoriaCiencia.PANES, EventoCiencia.CONCLUSAO, pane_id.hex))
            self.r.novos["panes"] += 1
