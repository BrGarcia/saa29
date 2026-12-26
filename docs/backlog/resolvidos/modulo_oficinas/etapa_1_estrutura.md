# Duas oficinas, etapa 1: estrutura

**Concluída em 24/12/2026** · Migration `c1a7e5d3b901` · [ADR-007](../../../architecture/adr/007-oficinas.md)

## O que mudou

- **Oficinas:** cadastro com sigla, nome e situação. BET ativa e BEI inativa. O Administrador ativa pela API; a janela em Configurações vem na etapa 6.
- **Contas:** onde o militar atua e quais janelas de outra oficina ele só consulta. Os Encarregados começam nas duas e os demais, na BET.
- **Vínculo com oficina inativa:** a tela não o mostra, e salvar a conta não o apaga. Sem isso, editar um Encarregado hoje tiraria dele a Elétrica.
- **Escopo:** lido do cadastro a cada requisição, em uma consulta só. Nenhuma rota o usa ainda; ele entra módulo a módulo.
- **Varredura de rotas:** as 115 rotas dos nove módulos estão classificadas. As ainda sem filtro aparecem como pendentes, com a etapa.
- **Banco de teste:** `python -m scripts.oficinas.banco_teste` copia o banco em uso, sem alterá-lo, ativa a BEI na cópia e cria sete contas fictícias. `python scripts/run_app.py --teste` abre a cópia na porta 8001.
- **ATA:** 42 capítulos. O nome só troca onde ainda era o original.

## Testes

`tests/unit/test_oficinas.py`, `tests/security/test_varredura_oficinas.py`, `tests/architecture/test_migracao_oficinas.py` e `tests/navegador_oficinas/test_nav_efetivo.py`.
