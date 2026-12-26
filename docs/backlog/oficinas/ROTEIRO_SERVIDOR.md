# Roteiro do servidor, só com a Eletrônica (etapa 7)

O código está pronto. Os passos abaixo dependem do servidor contratado e da sua autorização. A Elétrica continua inativa durante todo o período de testes.

## 1. Preparar o banco, neste computador

Com o sistema fechado:

1. Copie `saa29_local.db` e a pasta de fotos (`UPLOAD_DIR` no `.env`) para outro lugar.
2. Atualize o banco: `python -m alembic upgrade head`.
3. Tire as panes e inspeções de teste: `python scripts/maintenance/limpar_dados_producao.py`. Ele mostra o que vai sair, guarda uma cópia do banco e só continua se você digitar `LIMPAR`. **As fotos das panes são apagadas do disco**, e a cópia do banco não as inclui; por isso o passo 1.
4. Abra o sistema e confira. A primeira pane real será a `001/ELT/26`.

Ensaiei os passos 2 e 3 em uma cópia: saíram as 12 panes e as 10 inspeções, e continuaram as 22 aeronaves, os 727 itens, os 66 controles e o pedido.

## 2. Preparar o servidor

1. Instale o Docker e o nginx. HTTPS: [`ssl_https_vps/README.md`](../ssl_https_vps/README.md).
2. No `.env` do servidor:
   - `APP_ENV=production` e `APP_DEBUG=False`;
   - `APP_SECRET_KEY` nova, diferente da deste computador;
   - `ALLOWED_HOSTS` e `ALLOWED_ORIGINS` com o endereço do site;
   - `STORAGE_BACKEND=r2` e as cinco variáveis `R2_*`.
3. O nginx precisa enviar `X-Forwarded-For` e `X-Forwarded-Proto`, como no roteiro de HTTPS.

## 3. Levar o banco

⚠️ **Antes da primeira partida.** Sem banco no disco, o servidor usa a cópia do R2, e a que está lá é antiga.

1. Copie o banco do passo 1 para o servidor, como `banco.db`, na pasta do projeto.
2. Coloque-o no lugar: `docker-compose run --rm web cp banco.db /app/data/saa29.db`.
3. Inicie: `docker-compose up -d --build`.
4. No registro (`docker-compose logs web`), confira "Nada foi restaurado" e "Backup confirmado no R2".
5. Apague o `banco.db` da pasta do projeto.

## 4. Conferir

- [ ] Abrir pelo endereço seguro, em outro computador.
- [ ] Criar uma pane de teste e esperar três minutos: o registro mostra "Backup confirmado no R2".
- [ ] Reiniciar (`docker-compose restart web`): a pane continua lá.
- [ ] Restaurar o backup em uma cópia, neste computador. No PowerShell: `$env:DATABASE_URL = "sqlite+aiosqlite:///./conferencia.db"` e `python scripts/maintenance/r2_manager.py restore --se-ausente`. Abra o sistema nessa mesma janela, confira os dados e feche a janela.
- [ ] Errar a senha várias vezes em um computador até ele ser barrado: em outro, com outra conta, a entrada continua normal.
- [ ] Excluir a pane de teste. O número dela não volta: para a primeira real ser a 001, repita a limpeza antes de começar.

## 5. Período de testes

Cerca de seis meses, com a Elétrica inativa. O que aparecer vira item novo no [`PENDENCIAS.md`](PENDENCIAS.md). A entrada dela segue o [`ROTEIRO_ELETRICA.md`](ROTEIRO_ELETRICA.md).
