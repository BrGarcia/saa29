# LC-98 · Restos de desenvolvimento nas telas

> **Etapa:** 11 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-11-limpeza`

## Problema
Mensagens de depuração no console, um aviso em inglês ao salvar o P/N e, na janela de editar tipo de controle, uma ação que se repetia a cada abertura.

## Solução
As mensagens de depuração saíram de Configurações e do Dashboard. O aviso agora é "Part Number atualizado.". A janela responde uma vez só, quantas vezes for aberta.

## Verificação
No Chrome: abrir a janela três vezes, escolher um tipo e remover uma regra. Nenhuma mensagem de depuração no console.
