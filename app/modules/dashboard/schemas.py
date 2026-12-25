"""
app/modules/dashboard/schemas.py
Contratos Pydantic para o módulo de Dashboard Central.
Estes schemas são a fonte de verdade para a API e os testes.

`por_oficina` traz a parte de cada oficina que a pessoa vê naquela janela. A pane em
conjunto conta uma vez no total e aparece na parte das duas.
"""

from pydantic import BaseModel


class PaneCritica(BaseModel):
    """Resumo de uma pane aberta para exibição no card de panes."""
    id: str
    matricula: str
    sistema: str | None = None
    data_abertura: str  # ISO 8601 string
    oficinas: list[str] = []


class PanesDaOficina(BaseModel):
    abertas: int = 0
    resolvidas_mes: int = 0


class PanesSummary(BaseModel):
    """Resumo agregado do módulo de Panes."""
    total_abertas: int = 0
    total_resolvidas_mes: int = 0
    panes_criticas: list[PaneCritica] = []
    por_oficina: dict[str, PanesDaOficina] = {}


class VencimentosContagem(BaseModel):
    """Contagem de vencimentos agrupados por status."""
    ok: int = 0
    vencendo: int = 0
    vencido: int = 0
    prorrogado: int = 0


class VencimentosSummary(VencimentosContagem):
    por_oficina: dict[str, VencimentosContagem] = {}


class InspecaoDaOficina(BaseModel):
    oficina: str
    cumprida: bool              # sem cartão pendente, falta finalizar


class InspecaoAtiva(BaseModel):
    """Resumo de uma inspeção em andamento para exibição no card."""
    inspecao_id: str
    matricula: str
    tipos: list[str] = []       # ex: ["50h", "PS"]
    status: str
    data_fim_prevista: str | None = None  # ISO date string
    falta_finalizar: bool = False   # todas as partes listadas estão cumpridas
    oficinas: list[InspecaoDaOficina] = []


class MovimentacaoRecente(BaseModel):
    """Evento recente de instalação ou remoção de equipamento — cada um
    exibido como evento distinto, mesmo quando originados da mesma linha
    de `Instalacao` (instalação seguida de remoção)."""
    tipo: str                   # "INSTALACAO" | "REMOCAO"
    descricao: str              # ex: "VUHF-1 instalado (slot VUHF1)"
    aeronave_matricula: str | None = None
    data: str                   # ISO date string
    oficina: str


class AeronaveStatus(BaseModel):
    """Estado individual de uma aeronave na frota."""
    matricula: str
    status: str


class FrotaSummary(BaseModel):
    """Resumo da frota com contagens e estado individual de cada aeronave."""
    disponivel: int = 0
    operacional: int = 0
    indisponivel: int = 0
    inspecao: int = 0
    estocada: int = 0
    inativa: int = 0
    aeronaves: list[AeronaveStatus] = []


class DashboardResumo(BaseModel):
    """Schema raiz do endpoint GET /dashboard/resumo."""
    panes: PanesSummary = PanesSummary()
    vencimentos: VencimentosSummary = VencimentosSummary()
    inspecoes_ativas: list[InspecaoAtiva] = []
    movimentacoes_recentes: list[MovimentacaoRecente] = []
    frota: FrotaSummary = FrotaSummary()


class FrotaAgregadaItem(BaseModel):
    """Contadores agregados de uma aeronave para a tela inicial do mobile
    (GET /dashboard/frota) — elimina o N+1 de 1 requisição de panes por
    aeronave que a Frota mobile fazia antes (achado #6,
    docs/backlog/modulo_mobile/01_especificacao_mobile.md)."""
    aeronave_id: str
    matricula: str
    status: str
    panes_abertas: int = 0
    inspecoes_ativas: int = 0
    tarefas_pendentes: int = 0
    vencimentos_vencidos: int = 0
    vencimentos_vencendo: int = 0
    slots_vazios: int = 0
