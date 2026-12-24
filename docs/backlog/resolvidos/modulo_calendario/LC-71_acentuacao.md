# LC-71 · Textos sem acento e caracteres corrompidos

> **Etapa:** 9 · **Resolvido em:** 23/12/2026 · **Branch:** `fix/etapa-09-calendario`

## Problema
A tela mostrava "Calendario", "Inspecoes", "Proximo" e "Mes". Comentários do serviço estavam com caracteres corrompidos, e a carga inicial criava os tipos "Ferias" e "Servico".

## Solução
- Textos da tela, do menu, das mensagens e dos comentários corrigidos. O título passou de "Fevereiro De 2027" para "Fevereiro de 2027".
- Os tipos já gravados foram renomeados para "Férias" e "Serviço". Cor, ícone e visibilidade escolhidos em Configurações não mudam.
- A carga inicial não sobrescreve mais tipo existente. É a parte do Calendário no LC-103.

**Migration:** `f2b8d4a63c57`, só de dados.

## Verificação
`tests/unit/test_core_base.py`: nenhum arquivo de `app` ou `scripts` pode ter caracteres corrompidos. `tests/test_calendario.py`: a carga repetida não altera nada. Migration testada em cópia do banco, na ida e na volta.
