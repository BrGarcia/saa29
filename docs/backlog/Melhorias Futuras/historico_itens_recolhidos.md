# Histórico dos itens recolhidos para manutenção

> **Status:** ideia futura, sem data e sem código · **Origem:** pedido do responsável em 28/12/2026

## 1. Objetivo

Uma tela com o histórico dos itens recolhidos para manutenção.

## 2. Como acontece na prática

1. O item sai da aeronave e vai para a seção, quase sempre sem a pane confirmada.
2. Mais tarde, é instalado em outra aeronave para teste.
3. Só depois de confirmada a pane ele sai de circulação e vai para manutenção.

Por isso, **a remoção não deve perguntar se o item está com defeito**. A marcação vem depois, em um passo próprio.

## 3. O que já existe

- O sistema guarda cada instalação e cada remoção, com data, aeronave e militar.
- A consulta desse histórico por S/N está em [`historico_por_sn.md`](historico_por_sn.md).
- Item removido fica sem instalação e volta a ser oferecido no celular ([LC-121](../resolvidos/modulo_inventario/LC-121_trocar_sn_pelo_celular.md)).

## 4. A decidir

- Quem confirma a pane e tira o item de circulação.
- Quais situações o item pode ter: na seção, em teste, em manutenção, devolvido.
- Se o item fora de circulação deixa de ser oferecido para instalação.
