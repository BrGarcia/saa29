# Motivo e observação na Ciência de Alterações

> **Pedido do responsável:** 29/12/2026 · **Branch:** `feature/ciencia-motivo-observacao` · **Validação do responsável:** 29/12/2026

## Por quê

O histórico de um S/N mostrava onde a peça esteve, mas não o motivo de cada saída. Essa informação não se recupera depois, então precisa ser guardada desde o começo do uso real. O mantenedor não preenche nada a mais: quem completa, se quiser, é o encarregado.

## Como ficou

- **Observação**, opcional, em todos os cartões. Até 500 caracteres.
- **Motivo**, opcional, só nos cartões do inventário. Vale para a aeronave do cartão:

| Motivo | Quando usar |
|---|---|
| Retirada temporária | A peça saiu e deve voltar para esta aeronave |
| Troca experimental | Entrou outra peça, para ver se a falha some |
| Pane confirmada | A peça que saiu está com defeito |
| Correção de S/N | Nenhuma peça mudou, só o número estava errado |

- **Um cartão por troca.** Antes eram dois, o da peça que saiu e o da que entrou. A ciência grava as duas, com o mesmo motivo e observação, e o Desfazer retira as duas.
- **Remover e instalar depois, em dois passos,** continua em dois cartões, cada um com o seu motivo.
- **"Dar ciência em todos"** leva o que já estava escrito nos cartões. Os outros ficam em branco.
- **O texto não se perde** quando a lista recarrega nem quando a ciência é desfeita. Se outra pessoa deu ciência antes, a tela avisa que o texto não foi gravado.

## Onde fica guardado

`encarregado_ciencias.motivo` e `encarregado_ciencias.observacao` (migration `c5e8a1d7f324`). Ainda não aparecem em outra tela: servem à futura [consulta por S/N](../../Melhorias%20Futuras/historico_por_sn.md).

Para contar panes confirmadas de um S/N, use só o evento `REMOCAO`. A peça que entrou na mesma troca guarda o mesmo motivo, mas a defeituosa é a que saiu.

O Inventário passou a gravar a saída e a entrada de uma troca com o mesmo instante. É por ele que a Ciência reconhece a troca.

## Verificação

`tests/unit/test_encarregado.py` e, no Chrome, `tests/navegador_oficinas/test_nav_ciencia.py`. Migration aplicada, desfeita e reaplicada em uma cópia do banco de teste.
