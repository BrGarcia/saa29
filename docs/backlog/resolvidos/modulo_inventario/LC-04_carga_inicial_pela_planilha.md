# LC-04 · Carga pela planilha gravava números de série inventados

> **Etapa:** 4 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-04-equipamentos`

## Problema
Quando uma posição não estava na planilha do SILOMS, a carga em **Configurações → Carregamento Inventário** gravava `XXXXXXX-<posição>` como se fosse o número de série. O número inventado podia substituir o verdadeiro. Se a gravação de uma posição falhasse, a tela ainda dizia "Sucesso".

A conferência com o SILOMS, na tela Inventário, é outra função: só compara e nunca teve este defeito.

## Solução
**Decisões do responsável:** a posição fora da planilha não é alterada; o P/N que só muda depois do último "-" é aceito, sem coluna nova nem pergunta ao usuário.

- **Fora da planilha:** se estava vazia, continua vazia; se tinha equipamento, ele permanece. A prévia avisa, a tela não envia a posição e o servidor recusa se ela chegar.
- **Prefixo `XXXXXXX`:** recusado em qualquer cadastro de número de série.
- **P/N equivalente:** `MB211E-01` e `MB211E-03` servem na mesma posição; `QWE-123-ASD-01` e `QWE-123-XYZ-01`, não. A regra está em `part_number.py` e vale para a carga, a conferência e a instalação. O P/N idêntico tem prioridade. Se houver duas versões para a mesma posição, o sistema não escolhe.
- **Troca de posições:** a carga move um equipamento dentro da mesma aeronave, mas não tira nada de outra.
- **Resultado:** a janela fica aberta e lista o que não foi importado, com o motivo. Inclui S/N repetido na planilha.

**Limite aceito pelo responsável:** o SAA29 mostra o P/N da posição, não o final da peça instalada. Duas peças com o mesmo S/N e finais diferentes seriam tratadas como uma só. A chance é mínima e, se acontecer, a dúvida se resolve no SILOMS.

## Verificação
`tests/unit/test_inventario_regras.py` e `tests/unit/test_conferencia_siloms.py`. No Chrome, em cópia do banco: planilha com posição ausente, P/N `MB211E-03`, MDPs trocados, posição sem S/N e item de outra aeronave.

Falta testar com uma planilha real do SILOMS: ver a seção 5 do [roadmap](../../correcoes/ROADMAP_CORRECOES.md).
