# Roteiro da entrada da Elétrica (etapa 8)

O programa de carga está pronto. Os passos abaixo dependem das planilhas preenchidas pela Elétrica.

## 1. Receber as planilhas

Os modelos ficam em `docs/modelos_carga/`, só neste computador: planilha não vai para o Git. Guarde uma cópia deles e deixe as preenchidas **fora da pasta do projeto**, porque têm dados reais.

- `modelo_inventario_controles.xlsx`: P/N, posições, S/N, tipos, controles e efetivo.
- `modelo_panes_antigas.xlsx`: panes já resolvidas.

## 2. Ensaiar no banco de teste

```bash
python -m scripts.oficinas.banco_teste
python -m scripts.oficinas.carga inventario.xlsx panes.xlsx --autor t.admin --teste
python scripts/run_app.py --teste
```

O programa confere tudo e diz a aba e a linha de cada erro. **Com um erro, nada entra.** Sem erros, ele mostra o que vai entrar e pede a palavra `CARREGAR`. Com muitos itens, leva cerca de um minuto; `--lista erros.txt` guarda a lista completa.

| O que ele pode dizer | O que fazer |
|---|---|
| O P/N é da BET | Se ele passou para a Elétrica, acrescente `--transferir P/N`. Vão junto as posições, os S/N, os vencimentos e os P/N equivalentes, que a prévia lista. Senão, tire-o da planilha |
| Controle que entra vencido | Comparar com o controle da Elétrica. Se não bater, a data ou o intervalo está errado |
| S/N sem data de controle | Outros do mesmo P/N têm esse controle. Sem a data, ele entra como vencido |
| P/N ou S/N veio como número | Conferir os zeros à esquerda na plaqueta |
| Já está no sistema com outro dado | O programa não escolhe. Corrija a planilha ou o sistema |

Com alguém da Elétrica, na tela **Vencimentos**, compare os próximos vencimentos com o controle que ela usa hoje. Depois apague a pasta `var/tmp/oficinas`.

## 3. No dia, no banco em uso

Com o sistema fechado, nesta ordem:

1. Copie o banco e a pasta de fotos para outro lugar.
2. Faça a carga com a oficina **ainda inativa**: o mesmo comando do ensaio, com o seu login e sem `--teste`. Ele também guarda uma cópia do banco antes de gravar.
3. Abra o sistema e ative a BEI em **Configurações › Oficinas**.
4. Em **Efetivo**, crie as contas pela aba EFETIVO. A senha é definida ali, e nunca na planilha.
5. Cadastre as tarefas de inspeção dela em **Configurações**.

Se algo sair errado antes de a Elétrica começar a usar, volte a cópia do banco.

## 4. Conferir

- [ ] Uma conta da Elétrica abre a primeira pane, e uma da Eletrônica não a vê.
- [ ] Com uma conta da Eletrônica, tudo continua como antes.
- [ ] A Ciência da Elétrica abre vazia.
- [ ] A lista de ATA da Elétrica começa pelos cinco mais usados por ela.

## O que a carga faz

- **Panes:** entram resolvidas, numeradas pela data de abertura em cada ano (`001/BEI/24`), sem mudar a situação de nenhuma aeronave. Quem resolveu vira o nome na observação, se não tiver conta na oficina. O autor do registro é quem faz a carga.
- **Controles:** entram com a última execução e o vencimento já calculado. Os que contam por **horas de voo** ficam na planilha até esse controle existir no sistema.
- **Tipos de controle:** só entram os que algum item usa. A lista é uma só para as duas oficinas, e o aviso de um tipo que já existe não muda.
- **Repetir a carga** não duplica nada: serve para acrescentar linhas que faltaram. As panes novas recebem os números seguintes.
