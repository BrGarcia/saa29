# Guia — Envio de edições do acervo (.zip)

> **Sem vigência desde 23/12/2026.** Descreve o módulo antigo, retirado na etapa 10.6. Os manuais são atualizados em `/manuais/atualizar`.

> **Reescrito em 22/12/2026.** A versão anterior dizia que não havia envio pela tela. Ele existe desde agosto de 2026.

## ⚠️ Situação atual

**Não publique pela tela até a correção do LC-01.** O envio e o processamento terminam como concluídos, mas os PDFs extraídos são apagados no final: a busca funciona e nenhum documento novo abre. Use a linha de comando, na seção 2.

## 1. Como funciona o envio pela tela

Em **Configurações → Publicações**, que só o Administrador abre:

1. O usuário escolhe o ZIP, o rótulo da edição e o modo de processamento.
2. O navegador envia o arquivo em partes: direto ao Cloudflare R2 ou, em ambiente local, à própria aplicação.
3. No modo **agendado**, padrão, o processamento ocorre às 6h UTC (3h de Brasília). No modo **imediato**, começa ao fim do envio.
4. Um processo separado valida o ZIP, extrai, compara com a edição anterior e cria o índice de busca.
5. A edição fica **aguardando ativação**. O Administrador lê o relatório e decide.

Regras:

- só um envio ativo por vez, e no máximo cinco inícios por hora;
- tamanho máximo definido por `PUBLICACOES_UPLOAD_MAX_GB` (padrão 20);
- ao recarregar a página, o acompanhamento é retomado. Um envio interrompido no meio precisa ser refeito;
- a API também aceita o envio pelo Inspetor, mas a página não abre para esse perfil.

### Proteções

| Risco | Tratamento |
|---|---|
| Memória e tempo limite | Envio em partes e processamento em outro processo |
| Caminho malicioso no ZIP | Pacote recusado |
| ZIP que se expande demais | Limites de entradas, tamanho total e compressão |
| Programas dentro do disco | Ignorados, sem extração |

## 2. Caminho seguro hoje: linha de comando

1. Copie os manuais para a pasta definitiva, dentro de `var/publicacoes/acervo/Manuais/<edicao>/`.
2. Rode, a partir da raiz do projeto:

```bash
# Só mostra o que mudaria
python -m scripts.publicacoes.publicar --edicao 2027 --acervo var/publicacoes/acervo/Manuais/2027 --dry-run

# Publica, sem enviar cópia ao R2
python -m scripts.publicacoes.publicar --edicao 2027 --acervo var/publicacoes/acervo/Manuais/2027 --pular-upload
```

3. Leia o relatório em `var/publicacoes/relatorios/`.
4. Ative a edição em **Configurações → Publicações** e abra alguns documentos.

Não mova nem apague a pasta depois de publicar: o catálogo guarda esse caminho.

## 3. Referências

- [Operação do acervo](operacao_publicacoes.md)
- [Proposta que originou o envio pela tela](sugestao_envio.md)
- [Opções avaliadas](opcoes_upload_inspetor.md)
- [Situação do módulo](../../backlog/modulo_publicacoes/08_status_de_implementacao.md)
