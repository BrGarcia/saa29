# Subsistema da pane

**Situação:** aprovado em 26/12/2026, ainda sem código. Começa em branch própria, depois de fechada a `feature/oficinas-bet-bei`.

## Problema

"Procedimentos do FIM", na página da pane, lista todos os procedimentos do ATA escolhido. Em capítulos grandes, a lista é longa: 58 no ATA 34 e 32 no 42.

## Solução

Um segundo campo, **Subsistema (opcional)**, que aparece depois da escolha do sistema e traz só os daquele ATA. O subsistema são os quatro primeiros dígitos do procedimento: `34-15-00-810-801-A` é do `34-15`.

| No acervo de hoje | Só ATA | ATA + subsistema |
|---|---|---|
| Grupos com procedimento | 29 | 90 |
| Média por lista | 11 | 3 a 4 |
| Maior lista | 58 (ATA 34) | 17 (22-11) |

O ganho é maior nos ATA 34, 42, 24 e 28. No 23 e no 97 não há ganho: todos os procedimentos estão em um só subsistema.

## Regras

1. **O campo é opcional.** Em branco, tudo funciona como hoje. Pode ser preenchido ou trocado em "Editar", e trocar o sistema limpa o subsistema.
2. **Na página da pane,** a lista mostra os procedimentos do subsistema, com o botão "Ver todos do ATA". Um subsistema errado não pode esconder o procedimento certo.
3. **Subsistema sem procedimento no FIM continua na lista,** porque serve para classificar a pane. A página avisa e oferece a lista do ATA. Exemplo: 34-14.
4. **Títulos de grupo ficam fora:** `XX-00` e os que só reúnem outros, sem procedimento próprio, como 34-10 e 42-30.
5. **O servidor confere** se o subsistema é do ATA da pane.
6. **As panes que já existem** ficam sem subsistema.

## Nomes

Vêm dos títulos do AMM Parte 1, que cobre 87 dos 90 subsistemas com procedimento. Ajustes:

- sai o começo "Sistema" ou "Sistema de": "Sistema DME" vira "DME";
- só a primeira letra e as siglas em maiúsculas, com a ortografia atual ("voo");
- o **34-44** se chama **EGIR**, por decisão do responsável;
- 32-61, 73-32 e 77-21 não têm nome no AMM Parte 1: aparecem só com o código até alguém informar.

### Como ficam os dois capítulos simulados

| ATA 34 | Nome | Procedimentos |
|---|---|---|
| 34-13 | Pitot/estática | 2 |
| 34-14 | Indicação de temperatura do ar externo | 0 |
| 34-15 | Computação de dados anemométricos | 5 |
| 34-23 | Referência de proa reserva | 3 |
| 34-24 | Instrumentos de voo | 9 |
| 34-32 | ILS/MB/VOR | 7 |
| 34-44 | EGIR | 5 |
| 34-45 | Stormscope | 4 |
| 34-51 | DME | 4 |
| 34-52 | Transponder | 12 |
| 34-53 | ADF | 4 |
| 34-56 | Posicionamento global (GPS) | 3 |

| ATA 42 | Nome | Procedimentos |
|---|---|---|
| 42-21 | Processador de displays e missão | 15 |
| 42-31 | Head-up display | 3 |
| 42-32 | Displays multifuncionais | 14 |

## O que muda no sistema

- **Banco:** a lista de subsistemas, ligada ao sistema ATA, e um campo opcional na pane, com uma migration. A lista fica no banco para o campo funcionar sem o acervo de manuais.
- **Servidor:** lista por ATA, gravação na abertura e na edição, e filtro em `/manuais/api/falhas`.
- **Telas:** "Nova Ocorrência", "Editar Ocorrência" e a página da pane.
- **Testes:** subsistema de outro ATA recusado, pane sem subsistema igual a hoje, troca de sistema e o botão "Ver todos do ATA".

Ficam para depois: celular, carga inicial da Elétrica e totais por subsistema.
