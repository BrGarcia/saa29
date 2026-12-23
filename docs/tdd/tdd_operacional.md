# TDD: Operacional (Aeronaves / Panes)

Documentação de testes para o ciclo de vida operacional da frota e manutenção.

**Arquivos de testes:** `tests/unit/test_aeronaves.py`, `tests/unit/test_panes.py`

## 1. Cenários de Teste

### 1.1 Gestão de Aeronaves
| ID | Teste | Resultado Esperado | Status |
| :--- | :--- | :--- | :--- |
| CT-O01 | Cadastro de Aeronave | Criar registro com status DISPONIVEL. | ✅ |
| CT-O02 | Matrícula Duplicada | Lançar erro 409 Conflict. | ✅ |
| CT-O03 | Inativação de Aeronave | Mudar status para INATIVA (Toggle). | ✅ |
| CT-O04 | Listar Aeronaves | Filtrar inativas por padrão. | ✅ |

### 1.2 Gerenciamento de Panes
| ID | Teste | Resultado Esperado | Status |
| :--- | :--- | :--- | :--- |
| CT-O05 | Abertura de Pane | Nova pane associada à aeronave com status ABERTA. | ✅ |
| CT-O06 | Conclusão de Pane | Pane passa para RESOLVIDA, com data e autor. | ✅ |
| CT-O07 | Fechamento de Pane | Qualquer usuário autenticado pode concluir. | ✅ |
| CT-O08 | Histórico de Panes | Listar panes por período e aeronave. | ✅ |

---

## 2. Falhas Identificadas / Dívida Técnica
- Achados de 12/2026: LC-03 e LC-32 a LC-42 resolvidos, salvo a paginação de inspeções (LC-37), em [`achados_leitura_completa_2026-12.md`](../backlog/achados_leitura_completa_2026-12.md).
