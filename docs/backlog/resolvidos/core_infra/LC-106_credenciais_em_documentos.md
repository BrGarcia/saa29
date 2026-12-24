# LC-106 · Credenciais em texto claro dentro de documentos versionados

> **Etapa:** 0 · **Resolvido em:** 24/12/2026 · **Branch:** `fix/etapa-00-preparacao`

## Problema
Cinco documentos traziam os valores reais das chaves do Cloudflare R2 e de **três senhas** diferentes. O achado original citava uma só; a conferência automática encontrou as outras duas.

Os mesmos valores continuam no histórico do Git, inclusive em arquivos que já saíram do projeto, como `.env.backup` e `railway_local_variables.txt`.

## Solução
**Feito:** os valores foram trocados por marcadores (`<SENHA_REMOVIDA>`, `<R2_ACCESS_KEY_ID_REMOVIDO>` e semelhantes) em `docs/relatorio_seguranca.md`, `docs/legacy/IMPLEMENTATION_PLAN.md` e três arquivos de `docs/legacy/auditorias_antigas/`.

**Na etapa 11, por decisão do responsável**, porque o projeto ainda não guarda dado sensível:

1. Criar chaves novas do R2: **feito em 23/12/2026**. Estão só no `.env`. A cópia dos manuais foi enviada e baixada de volta, com os 12.727 arquivos idênticos.
2. Apagar a chave antiga na Cloudflare: **feito pelo responsável em 24/12/2026**.
3. Confirmar que nenhuma conta usa as senhas expostas: **conferido em 24/12/2026**. As três eram senhas iniciais da conta `admin`, sugeridas nos primeiros documentos e scripts. Nenhuma das quatro contas do banco local nem o `.env` as usa.

**Antes do lançamento final:** limpar o histórico do Git (abaixo). Até lá ele é mantido, por segurança, por decisão do responsável em 22/12/2026.

### Limpeza do histórico do Git
Fazer **depois** de trocar as credenciais e com todas as branches já mescladas. A limpeza não substitui a troca: quem já copiou o repositório continua com os valores.

1. Guardar uma cópia completa: `git clone --mirror https://github.com/BrGarcia/saa29 saa29-copia.git`.
2. Instalar a ferramenta: `pip install git-filter-repo`.
3. Em um clone novo, remover os arquivos e trocar os valores no histórico inteiro:

   ```bash
   git filter-repo --invert-paths \
     --path .env.backup --path railway_local_variables.txt --path cookies.txt \
     --path-glob '*.db.bak*' --path-glob '*.db-shm' --path-glob '*.db-wal' \
     --path var/db.bak --path-glob 'var/db.r2tmp-*'
   git filter-repo --force --replace-text ../valores_a_remover.txt
   ```

   `valores_a_remover.txt` tem um valor por linha e fica **fora** do projeto.
4. Conferir o resultado e reenviar tudo: `git push --force --all`.
5. Baixar o projeto de novo em cada máquina. Uma cópia antiga enviada por engano traz os valores de volta.

O GitHub guarda as versões antigas dos 11 pull requests, que esse envio não altera. Para eliminá-las, é preciso pedir a remoção ao suporte do GitHub ou recriar o repositório. Os códigos de commit citados nos documentos também mudam.

## Verificação
Busca automática por todos os valores nos arquivos versionados: nenhuma ocorrência.
