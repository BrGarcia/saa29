# Dashboard de Testes TDD - SAA29

Este diretório centraliza a documentação de todos os testes do sistema, organizados por domínios de negócio. Para implementar novos testes, oriente-se pelos documentos específicos abaixo.

## 1. Situação geral

> Atualizado em 22/12/2026. A suíte tem **838 testes**: 835 passam e 3 são pulados quando falta o acervo de manuais. A cobertura percentual não foi medida nesta revisão.

| Domínio | Documento | Arquivos principais |
| :--- | :--- | :--- |
| **Auth e usuários** | [tdd_auth.md](tdd_auth.md) | `unit/test_auth*.py`, `security/` |
| **Operacional** | [tdd_operacional.md](tdd_operacional.md) | `unit/test_aeronaves*.py`, `unit/test_panes*.py`, `unit/test_inspecoes*.py` |
| **Logística** | [tdd_logistica.md](tdd_logistica.md) | `unit/test_equipamentos*.py`, `unit/test_inventario.py`, `unit/test_gestao_inventario.py`, `unit/test_vencimentos*.py` |
| **Publicações** | — | `unit/test_publicacoes_*.py`, `integration/test_publicacoes_*.py` |
| **Pedidos, efetivo, encarregado, calendário, dashboard e mobile** | — | `unit/test_pedidos.py`, `test_efetivo.py`, `test_encarregado.py`, `test_dashboard.py`, `test_mobile.py`; `tests/test_calendario.py` |

**Lacunas conhecidas:** a suíte roda sem chaves estrangeiras (LC-20) e não pega os defeitos de [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md). Cada correção deve começar por um teste que reproduza o achado.

---

## 2. Estrutura de Documentação

Para manter a organização, não criamos arquivos por "funcionalidade", mas por **Domínio**:

1.  **[tdd_auth.md](tdd_auth.md):** Tudo relacionado a login, tokens JWT, criação de usuários e níveis de acesso (RBAC).
2.  **[tdd_operacional.md](tdd_operacional.md):** Ciclo de vida da aeronave e gerenciamento de panes (abertura, fechamento, correção).
3.  **[tdd_logistica.md](tdd_logistica.md):** Catálogo de PNs, controle de números de série, situação do inventário nas aeronaves e regras de periodicidade/vencimento.

---

## 3. Como usar com Agentes de IA

Quando solicitar a criação de um teste, basta dizer:
> "Leia a pasta `docs/tdd/` e implemente os testes pendentes no domínio de [Logística/Operacional/Auth]."

Os arquivos seguem o padrão:
- **Cenários de Teste (CT):** Descrição clara da entrada e resultado esperado.
- **Falhas Conhecidas:** Registro de bugs encontrados que impedem o teste de passar (Dívida Técnica).

---

## 4. Comandos Rápidos

```bash
# Rodar todos os testes
python -m pytest

# Rodar um domínio específico
python -m pytest tests/unit/test_auth.py
python -m pytest tests/unit/test_aeronaves.py tests/unit/test_panes.py
python -m pytest tests/unit/test_equipamentos.py tests/unit/test_inventario.py tests/unit/test_gestao_inventario.py
```
