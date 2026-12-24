# Atualização pelo DVD em Configurações e consulta das edições antigas

> **Pedido do responsável** · **Feito em:** 24/12/2026 · **Branch:** `feat/manuais-completar-revisao`

## O que mudou
- **Configurações → Manuais e Publicações** tem o campo **Atualizar os manuais**, com **Escolher pasta**. Configurações continua só do Administrador; Inspetor e Encarregado usam **Manuais → Atualizar**, que faz o mesmo.
- **Reconhece o DVD** (`Program` ou `Program_Operational`) pelo conteúdo, escolhendo o drive, a pasta do DVD, a pasta `Data` ou os dois DVDs juntos. A tela diz qual foi identificado.
- **Defeito corrigido junto:** escolhida a raiz do DVD ou a pasta `Data`, o sistema ignorava `Data-ALX`, onde está a geração mais nova, e oferecia a antiga.
- **Só os manuais com revisão mais nova vêm marcados.** A troca é do manual inteiro, para não misturar revisões.
- **Edição antiga consultável:** a que sai fica guardada e aparece na página do manual, para todos. A tela, o documento e a impressão avisam que ela não vale para o serviço. Ela não entra na busca, nos favoritos nem nas anotações.

## Limites
- O DVD operacional só traz a data das revisões na pasta `version`, ao lado da `Data`. Escolhida só a `Data` dele, a tela avisa e não marca nada sozinha.
- Cada edição guardada ocupa o tamanho do manual. Administrador, Inspetor ou Encarregado apaga em **Atualizar → Edições antigas guardadas**.

## Verificação
`test_origem.py`, `test_edicoes.py` e `test_nav_atualizar.py`. Com os DVDs reais, por pasta, por drive e pela `Data`: identificação certa em todos os casos.
