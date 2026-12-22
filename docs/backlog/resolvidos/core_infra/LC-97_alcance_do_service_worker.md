# LC-97 · Service Worker do celular controlava o computador

> **Etapa:** 1 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-01-core`

## Problema
O recurso que permite instalar o SAA29 no celular era registrado para o site inteiro. Em qualquer navegador que tivesse aberto a versão `/m/`, ele passava a controlar também as telas do computador.

## Solução
- O registro passou a valer só para `/m/`, por decisão do responsável.
- Nos navegadores que já tinham o registro antigo, ele se atualiza e se remove sozinho.

A primeira tentativa, de remover o registro pelo `app.js`, falhou no teste: o registro antigo entregava o `app.js` velho, do próprio cache, e o código novo nunca rodava. Por isso a remoção fica no próprio `sw.js`.

## Verificação
Conferido no Chrome, instalando a versão antiga e depois subindo a nova no mesmo endereço: o registro antigo sai sozinho, as telas do computador ficam livres e o novo controla só `/m/`.
