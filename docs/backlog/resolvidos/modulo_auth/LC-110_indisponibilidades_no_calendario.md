# LC-110 · Indisponibilidades do efetivo sem tela

> **Etapas:** 2 e 6 · **Resolvido em:** 22/12/2026 · **Branches:** `fix/etapa-02-auth` e `fix/etapa-06-panes`

## Problema
O sistema tinha dois lugares para férias, serviço e dispensa: o Calendário, com tela, e uma API do Efetivo, sem tela e sem nenhum registro. Quem distribui o serviço não via quem estava fora da manutenção.

## Solução
Decisão do responsável, em 22/12/2026: lançar **só no Calendário** e mostrar a indisponibilidade onde ela importa, sem formulário novo.

- **Todo evento de um militar no Calendário conta como indisponibilidade.** Não há opção para configurar.
- A tela Efetivo ganhou a coluna **Situação hoje**: "Disponível" ou "Indisponível: Férias até 10/01".
- O Dashboard ganhou a caixa **Efetivo hoje**, ao lado do Calendário, com todos os militares ativos, a situação de cada um e o total de disponíveis. Os indisponíveis vêm primeiro. Um clique abre a tela Efetivo, que antes só tinha acesso por Configurações, exclusiva do Administrador.
- A regra fica em um só arquivo, `situacao_efetivo.js`, usado pelas duas telas.
- Eventos particulares, como consulta, só aparecem para o próprio militar, o Encarregado e o Administrador. Os demais veem "—", e não "Disponível", para não receber uma informação errada.
- A API antiga, o módulo `app/modules/efetivo` e a tabela `indisponibilidades` foram removidos. A migration para, sem apagar nada, se encontrar algum registro real.

- **Na etapa 6:** ao escolher o responsável por uma pane, a lista mostra a indisponibilidade ao lado do nome, e um aviso aparece abaixo. A escolha continua livre.

## Verificação
`tests/test_calendario.py`: início e fim do dia no fuso da unidade, dois eventos no mesmo dia, evento excluído e evento particular. Migration testada em cópia do banco, na ida e na volta. Tela conferida no Chrome como Administrador e como Mantenedor.
