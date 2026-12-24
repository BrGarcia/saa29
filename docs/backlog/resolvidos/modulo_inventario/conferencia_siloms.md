# Conferência do inventário com a planilha do SILOMS

> **Status:** implementado na branch `development` em 22/12/2026. Aguarda teste com uma planilha real.
> **Mockup aprovado:** [`mockups/conferencia_siloms/index.html`](../../mockups/conferencia_siloms/index.html)

## 1. Por que existe

O SILOMS é o sistema oficial da FAB. O SAA29 é o sistema de uso diário, e o que muda nele é levado depois para o SILOMS. Quando um equipamento é retirado e nada entra no lugar, o SILOMS pode ficar desatualizado. A conferência mostra essas diferenças sem alterar nenhum dos dois sistemas.

## 2. Como usar

1. Em **Inventário**, clique em **Conferir com SILOMS**.
2. Escolha a aeronave e a planilha `.xlsx` baixada do SILOMS.
3. Veja a tabela. As diferenças aparecem primeiro, e os botões filtram por resultado.
4. Se precisar de papel, clique em **Imprimir PDF** e escolha "Salvar como PDF" ou uma impressora.

Disponível para qualquer usuário autenticado.

## 3. Regras

A comparação usa P/N e posição, sem diferenciar maiúsculas nem espaços nas pontas. Da planilha são lidas as colunas B (P/N), E (posição) e F (S/N), a partir da linha 2.

| Resultado | Quando |
|---|---|
| **SN diferente** | Os números são distintos, ou falta S/N em um dos lados |
| **Não localizado** | O P/N, naquela posição, não está na planilha. A linha mostra uma pista: outra posição, P/N parecido ou P/N ausente |
| **Igual** | Mesmo S/N, ou sem S/N nos dois |
| **Não comparado** | Beacon (`DK120`), que tem controle próprio. Sem filtro na tela: aparece só em "Todas" |

- **P/N:** o P/N que só difere depois do último "-" vale como o mesmo equipamento: compara-se o S/N, e a linha avisa "P/N no SILOMS: MB211E-03". *(etapa 4, [LC-04](LC-04_carga_inicial_pela_planilha.md))*
- **Nada é gravado:** nem o resultado, nem o arquivo. Para rever, carregue a planilha de novo ou guarde o PDF.
- **Aeronave:** vale a escolhida na tela. Se o nome do arquivo tiver a matrícula de outra, a tela avisa antes de comparar.
- **Impressão:** o PDF leva só as posições do filtro escolhido e avisa quando a lista é parcial. Para a lista completa, use "Todas". *(ajuste pedido na validação, em 22/12/2026)*
- **Ordem:** na tela, diferenças primeiro. No papel, a ordem do inventário, com a coluna REAL em branco para a leitura da plaqueta.
- **Limites:** arquivo de até 5 MB (50 MB descompactado) e 20 conferências por minuto por endereço.

## 4. O que mudou no código

| Arquivo | Mudança |
|---|---|
| `app/modules/equipamentos/conferencia_service.py` | Novo. Compara e classifica cada posição |
| `app/modules/equipamentos/router.py` | Nova rota `POST /equipamentos/inventario/conferencia-siloms` |
| `app/modules/equipamentos/schemas.py` | `ResultadoConferencia`, `ConferenciaSilomsItem`, `ConferenciaSilomsOut` |
| `app/modules/equipamentos/xlsx_service.py` | A leitura da planilha virou `ler_planilha_siloms`, usada também pela importação, cujo comportamento não mudou |
| `app/web/templates/inventario.html` | Botão, janela e folha de impressão |
| `app/web/static/js/conferencia_siloms.js`, `app/web/static/css/conferencia_siloms.css` | Novos |
| `app/web/static/js/inventario.js` | A coluna "S/N (SILOMS)" passou a se chamar "S/N (SAA29)", porque sempre mostrou o número do SAA29 |

Sem migration e sem dependência nova. **CSP:** nenhum script inline, `on*=` ou `innerHTML`; os dados entram na página como texto.

## 5. Verificação

- `tests/unit/test_conferencia_siloms.py`: 14 testes, entre eles o que confirma que nada é gravado.
- Suíte completa: 838 testes, 835 passam e 3 são pulados.
- Chrome, com servidor e cópia do banco isolados: fluxo completo como Mantenedor, tema escuro, largura de celular e PDF em uma página, sem bloqueio de CSP.

## 6. Em aberto

1. **Testar com uma planilha real,** entre as etapas 10 e 11 das [correções](../../correcoes/ROADMAP_CORRECOES.md), ou antes, se houver planilha. Os testes usaram planilhas montadas a partir do formato que o importador já lia.
2. **Equipamento desinstalado:** se o SILOMS apagar a linha, em vez de deixá-la sem S/N, o item sai como "Não localizado", e não como "SN diferente".
3. **Finais de P/N:** resolvido na etapa 4. Ver a seção 3.
4. **Carga inicial:** o defeito da importação em Configurações foi corrigido na etapa 4. Ver [LC-04](LC-04_carga_inicial_pela_planilha.md).
