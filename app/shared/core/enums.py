"""
app/core/enums.py
Centraliza todos os Enumeradores do sistema SAA29.
"""

import enum


class StatusPane(str, enum.Enum):
    """
    Status possíveis de uma pane aeronáutica.
    Transições permitidas:
        ABERTA → RESOLVIDA
    """
    ABERTA = "ABERTA"
    RESOLVIDA = "RESOLVIDA"


class StatusItem(str, enum.Enum):
    """Status de um item de equipamento (por número de série)."""
    ATIVO = "ATIVO"
    ESTOQUE = "ESTOQUE"
    REMOVIDO = "REMOVIDO"


class StatusVencimento(str, enum.Enum):
    """Status de um controle de vencimento de manutenção."""
    OK = "OK"
    VENCENDO = "VENCENDO"
    VENCIDO = "VENCIDO"
    PRORROGADO = "PRORROGADO"


class OrigemControle(str, enum.Enum):
    """
    Define se o controle de vencimento foi herdado automaticamente
    do tipo de equipamento ou adicionado especificamente ao item.
    """
    PADRAO = "PADRAO"       # herdado do equipamento
    ESPECIFICO = "ESPECIFICO"   # adicionado diretamente ao item


class TipoPapel(str, enum.Enum):
    """
    Papel/função de um usuário responsável por uma pane.
    Perfis do sistema (v2.0):
        - MANTENEDOR: execução de manutenção
        - ENCARREGADO: gestão operacional (+ permissões do mantenedor)
        - INSPETOR: fiscalização e validação (não executa)
        - ADMINISTRADOR: gestão total do sistema (+ cadastro de aeronaves e efetivo)
    """
    MANTENEDOR = "MANTENEDOR"
    ENCARREGADO = "ENCARREGADO"
    INSPETOR = "INSPETOR"
    ADMINISTRADOR = "ADMINISTRADOR"


class Janela(str, enum.Enum):
    """
    Janela que o Administrador pode liberar para consulta em outra oficina
    (ADR-007). Frota, Efetivo, Calendário, manuais e publicações são de todos.
    """
    PANES = "PANES"
    INSPECOES = "INSPECOES"
    INVENTARIO = "INVENTARIO"
    VENCIMENTOS = "VENCIMENTOS"
    PEDIDOS = "PEDIDOS"
    CIENCIA = "CIENCIA"


class StatusAeronave(str, enum.Enum):
    """Status operacional de uma aeronave."""
    DISPONIVEL = "DISPONIVEL"
    OPERACIONAL = "OPERACIONAL"
    INDISPONIVEL = "INDISPONIVEL"
    INSPECAO = "INSPEÇÃO"
    ESTOCADA = "ESTOCADA"
    INATIVA = "INATIVA"


class TipoAnexo(str, enum.Enum):
    """Tipo de arquivo permitido como anexo de pane."""
    IMAGEM = "IMAGEM"
    DOCUMENTO = "DOCUMENTO"


class StatusInspecao(str, enum.Enum):
    """Status operacional de uma inspeção."""
    ABERTA = "ABERTA"
    EM_ANDAMENTO = "EM_ANDAMENTO"
    CONCLUIDA = "CONCLUIDA"
    CANCELADA = "CANCELADA"


class StatusTarefaInspecao(str, enum.Enum):
    """Status de uma tarefa de inspeção."""
    PENDENTE = "PENDENTE"
    CONCLUIDA = "CONCLUIDA"
    NA = "N/A"


class TipoPublicacao(str, enum.Enum):
    """Tipo de publicação avulsa."""
    BO = "BO"
    BS = "BS"
    NPO = "NPO"
    BT = "BT"
    OUTRO = "OUTRO"


class StatusPublicacaoAvulsa(str, enum.Enum):
    """
    Estado de vigência de uma publicação avulsa.

    SUBSTITUIDO aponta para a publicação que a sucede via
    `substituida_por_id` — a cadeia de substituição é o que permite navegar
    da revisão antiga para a vigente sem descartar o histórico.
    """
    VIGENTE = "VIGENTE"
    CANCELADO = "CANCELADO"
    SUBSTITUIDO = "SUBSTITUIDO"


class StatusPedido(str, enum.Enum):
    """
    Status do ciclo de vida administrativo do pedido.
    Transições permitidas (RN-10): PENDENTE → ATENDIDO | CANCELADO.
    Ambos os estados finais são terminais — não há transição de volta.
    """
    PENDENTE = "PENDENTE"
    ATENDIDO = "ATENDIDO"
    CANCELADO = "CANCELADO"


class TipoPedido(str, enum.Enum):
    """Prioridade/urgência do pedido. EMERGENCIA exige numero_emergencia (RN-03)."""
    NORMAL = "NORMAL"
    EMERGENCIA = "EMERGENCIA"


class CategoriaCiencia(str, enum.Enum):
    """Categoria de origem de uma alteração pendente de ciência do Encarregado."""
    PANES = "PANES"
    INSPECAO = "INSPECAO"
    INVENTARIO = "INVENTARIO"
    VENCIMENTOS = "VENCIMENTOS"


class EventoCiencia(str, enum.Enum):
    """
    Tipo de evento dentro de uma categoria — discrimina registros da mesma
    linha de origem que geram mais de um evento (ex.: uma linha em
    `instalacoes` produz um evento de INSTALACAO e, depois, um de REMOCAO).
    """
    CONCLUSAO = "CONCLUSAO"        # Pane resolvida
    EXECUCAO = "EXECUCAO"          # Tarefa de inspeção concluída / vencimento executado
    INSTALACAO = "INSTALACAO"      # Componente instalado
    REMOCAO = "REMOCAO"            # Componente removido
    PRORROGACAO = "PRORROGACAO"    # Vencimento prorrogado


class MotivoMovimentacao(str, enum.Enum):
    """Por que a peça saiu ou entrou, visto da aeronave do cartão. Opcional na ciência."""
    RETIRADA_TEMPORARIA = "RETIRADA_TEMPORARIA"  # Saiu e deve voltar para esta aeronave
    TROCA_EXPERIMENTAL = "TROCA_EXPERIMENTAL"    # Entrou outra, para ver se a falha some
    PANE_CONFIRMADA = "PANE_CONFIRMADA"          # A que saiu está com defeito
    CORRECAO_SN = "CORRECAO_SN"                  # Nenhuma peça mudou: o S/N estava errado



class EntidadeAuditada(str, enum.Enum):
    """Entidades de dados mestres do inventário cobertas por auditoria."""
    MODELO_EQUIPAMENTO = "MODELO_EQUIPAMENTO"
    SLOT = "SLOT"
    ITEM = "ITEM"


class AcaoAuditoria(str, enum.Enum):
    """Ação registrada em auditoria_dados_mestres. Trilha append-only — RN-09."""
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
