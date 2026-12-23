# LC-65 · Trigrama, horário e ordem nos PDFs

> **Etapa:** 7 · **Resolvido em:** 22/12/2026 · **Branch:** `fix/etapa-07-inspecoes`

## Problema
Militar sem trigrama saía como "None", os horários saíam em UTC, e o inventário não tinha ordem definida.

## Solução
- Sem trigrama, vale o nome, também na tela.
- Datas e horas no fuso da unidade. Início e DPE mostram só o dia.
- Inventário e vencimentos na ordem da tela de Inventário.
- A coluna "SILOMS" passou a "S/N no SAA29", que é o que ela mostra, e "REAL" a "S/N real".
- **Encontrado na correção:** a tarefa `N/A` saía com as caixas em branco, como pendente. Agora sai como "NÃO APLICÁVEL".

## Verificação
`tests/unit/test_inspecoes_regras.py` e os PDFs conferidos em imagem.
