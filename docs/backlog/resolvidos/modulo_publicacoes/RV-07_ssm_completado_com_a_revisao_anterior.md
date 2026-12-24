# RV-07 · Desenhos do SSM que não vieram no DVD

> **Origem:** [revisão dos achados](../../revisao_dos_achados_2026-12-23.md) · **Resolvido em:** 24/12/2026 · **Branch:** `feat/manuais-completar-revisao`

## Problema
O sumário do SSM em uso (Rev. 13, 17/06/2020) lista 205 desenhos, e o DVD trouxe 91. Os outros não estão marcados como eliminados.

## Regra aprovada pelo responsável
1. Vale sempre a revisão mais nova de cada manual.
2. O que o sumário cita e não veio é completado com a revisão anterior.
3. O documento fica no lugar normal dele, com o aviso "Revisão anterior: Rev. 10, 25/04/2016".
4. Quando chegar um DVD com o documento, ele substitui o antigo sozinho.

## Solução
- `app/modules/manuais/completar.py` lê os sumários do manual e copia o que falta. Só completa manuais cujos arquivos têm o código no nome (`21-00-80-102`). Documento eliminado, ou fora do sumário, não volta.
- Ao lado de cada PDF completado fica um arquivo `.anterior`, com a revisão de onde ele veio. O aviso aparece na lista, na busca, no documento, nos favoritos e no rodapé da impressão.
- A regra roda sozinha em toda atualização. As fontes são a revisão que estava em uso e a geração mais antiga do mesmo DVD.
- Os completados não contam na comparação com o DVD nem em "o que mudou nesta revisão".

## Resultado no acervo
SSM com **203 de 205** desenhos, 112 deles com aviso. Os 28-21-83 e 28-21-84, página 103, não existem em nenhum DVD. Nenhum arquivo anterior do manual mudou (MD5). Nos outros 50 manuais a regra não acrescenta nada.

## Verificação
`tests/manuais/test_completar.py` e atualização pelo Chrome com o DVD Program real, numa cópia do sistema: mesmo resultado.
