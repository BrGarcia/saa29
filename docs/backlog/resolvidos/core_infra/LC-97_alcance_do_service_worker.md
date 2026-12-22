# LC-97 · Service Worker do celular controlava o computador

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
O recurso que permite instalar o SAA29 no celular era registrado para o site inteiro. Em qualquer navegador que tivesse aberto a versão `/m/`, ele passava a controlar também as telas do computador.

## Solução
- O registro passou a valer só para `/m/`, por decisão do responsável.
- `app.js` remove o registro antigo dos navegadores que já o tinham.

## Verificação
Conferido no Chrome: o registro antigo é removido ao abrir uma tela do computador, e o novo controla só `/m/`.
