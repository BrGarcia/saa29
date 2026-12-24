# LC-117 · Campo obrigatório só com espaços

> **Etapa:** 11 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-11-limpeza`

## Problema
A API aceitava só espaços em campos obrigatórios. Ao apagar o nome de um militar na edição, a tela dizia que os dados foram atualizados, sem mudar o nome. Vem do RV-03 da [revisão dos achados](../../revisao_dos_achados_2026-12-23.md).

## Solução
Uma regra única, em `app/shared/core/texto.py`: retira os espaços das pontas e responde "não pode ficar em branco". Pedidos e Inventário passaram a usar a mesma. A senha não é alterada.

| Módulo | Campos |
|---|---|
| Inspeções | Código e nome do tipo; título da tarefa |
| Efetivo | Nome, posto e usuário |
| Publicações avulsas | Número, emissor, título e ementa |
| Inventário | Justificativa da exclusão |

## Verificação
Testes por campo, na criação e na edição. No Chrome, em cópia do banco: editar o militar com nome vazio mostra o aviso e mantém a janela aberta. O banco local não tem nenhum desses campos em branco no Efetivo e em Inspeções.
