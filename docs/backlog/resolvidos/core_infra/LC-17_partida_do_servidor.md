# LC-17 · Ambiente e pacotes na partida do servidor

> **Etapa:** 12 · **Resolvido em:** 24/12/2026 · **Branch:** `feature/oficinas-bet-bei` (etapa 7 das oficinas)

## Problema
Sem `APP_ENV` no `.env`, o script de partida se considerava em produção, mas o aplicativo não: ele ficava em modo de desenvolvimento. E cada partida instalava pacotes pela internet, o que atrasava o início e podia trazer uma versão diferente.

## Solução
`scripts/start.sh` repassa `APP_ENV` ao aplicativo. Os pacotes vêm só da imagem, montada em `docker-compose up -d --build`. Se o backup da partida falhar, o servidor inicia mesmo assim e avisa.

## Verificação
Partida simulada com cada passo falhando, e `tests/unit/test_hospedagem.py`.
