# Duas oficinas, etapa 7: servidor

**Código concluído em 24/12/2026** · Sem migration · Falta o que depende do servidor contratado

## O que mudou

Os quatro achados de hospedagem, cada um com o seu registro:

- [LC-05](../core_infra/LC-05_restauracao_do_r2.md): reiniciar não troca o banco, e o backup é conferido.
- [LC-17](../core_infra/LC-17_partida_do_servidor.md): ambiente e pacotes na partida.
- [LC-18](../core_infra/LC-18_endereco_atras_do_proxy.md): endereço real atrás do nginx.
- [LC-19](../core_infra/LC-19_limpezas_uma_vez.md): limpezas em um processo só.

## Ensaio da limpeza

Em uma cópia do banco, `limpar_dados_producao.py` tirou as 12 panes e as 10 inspeções com tudo o que era delas. Aeronaves, inventário, vencimentos, pedido e oficinas ficaram, nenhuma ligação quebrou, e a pane seguinte saiu como `001/BET/26`.

## O que falta

Limpeza no banco em uso, publicação e período de testes: [`ROTEIRO_SERVIDOR.md`](../../oficinas/ROTEIRO_SERVIDOR.md).
