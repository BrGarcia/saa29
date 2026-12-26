# Duas oficinas, etapa 3: Inventário, Vencimentos e horas de voo

**Concluída em 24/12/2026** · Migration `e7f1c4a9b206` · [ADR-007](../../../architecture/adr/007-oficinas.md)

## O que mudou

- **A oficina é a do P/N.** Posições, itens, instalações e vencimentos herdam. O filtro é um só, `equipamentos/oficina.py`, usado pelos dois módulos. Os 26 P/N do banco em uso ficam com a BET.
- **Trocar a oficina do P/N** em Configurações leva tudo junto e fica na trilha de auditoria.
- **Alterar:** ajuste, instalação, remoção, execução, prorrogação e cancelamento conferem a oficina. Item de uma não entra em posição de outra, mesmo com P/N compatível.
- **Planilhas do SILOMS:** cada um confere o que vê e carrega onde atua. A comparação conhece as posições das duas; sem isso, a linha de uma oficina viraria pista errada para a outra.
- **Aviso por tipo de controle:** `dias_aviso`, que vale na matriz, no Dashboard, no Calendário e nos dois PDFs. O de 7 dias da prorrogação não mudou.
- **Horas de voo:** janela na Frota, com a frota toda, lançamento por data e histórico. Lançam o Encarregado e o Administrador. O cadastro da aeronave deixou de aceitar horas.
- **Telas:** etiquetas em Inventário, Vencimentos, conferência com o SILOMS e Configurações, também no celular. Quem só consulta vê sem os botões.

## Decisões tomadas no caminho

- Ajustar uma posição que não existe agora responde `404`, e não mais uma mensagem dentro de um `200`. Assim, a posição de outra oficina e a que não existe dão a mesma resposta.
- O tipo de controle continua um cadastro único para as duas oficinas. Se a Elétrica precisar de outra antecedência para o mesmo nome, basta criar outro tipo.
- As regras de periodicidade saem em ordem de P/N. Antes a ordem era a do banco.

## Conferência

Na cópia do banco em uso, as respostas por perfil ficaram iguais às de antes, a não ser pelos campos novos e pela ordem das regras.

`tests/unit/test_inventario_oficinas.py`, `tests/unit/test_horas_voo.py`, `tests/architecture/test_migracao_oficinas.py`, `tests/security/test_varredura_oficinas.py` e `tests/navegador_oficinas/test_nav_equipamentos.py`.

O que depende da Elétrica está em [PENDENCIAS.md](../../oficinas/PENDENCIAS.md).
