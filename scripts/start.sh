#!/bin/bash
# Partida do servidor no contêiner. As dependências vêm da imagem (docker-compose up --build).
set -e
export PYTHONPATH=$PYTHONPATH:.
# Sem APP_ENV no .env, vale produção também para o aplicativo, e não só para este script.
export APP_ENV="${APP_ENV:-production}"
ENABLE_DEV_SEEDS="${ENABLE_DEV_SEEDS:-false}"

echo "🚀 Iniciando SAA29 (${APP_ENV})..."

if [ -n "$UPLOAD_DIR" ]; then
    mkdir -p "$UPLOAD_DIR"
fi

# 1. Só traz o banco do R2 se não houver nenhum no disco, como em um servidor novo.
if [ -n "$R2_BUCKET_NAME" ]; then
    python scripts/maintenance/r2_manager.py restore --se-ausente
fi

echo "🔄 Rodando migrações (Alembic)..."
python -m alembic upgrade head

echo "🔧 Inicializando banco de dados (Bootstrap)..."
python -m scripts.db.init_db

# 2. Dados de teste, só com a opção explícita e fora de produção.
if [ "$APP_ENV" != "production" ] && [ "$ENABLE_DEV_SEEDS" = "true" ]; then
    echo "🌱 Populando dados de teste (Seed)..."
    python -m scripts.seed.seed
fi

# 3. Cópia depois das migrações. Falhar aqui não impede a partida: o sistema tenta de novo
#    na próxima gravação.
if [ -n "$R2_BUCKET_NAME" ]; then
    python scripts/maintenance/r2_manager.py backup || echo "⚠️ Backup no R2 falhou. O sistema vai iniciar mesmo assim."
fi

echo "✨ Iniciando servidor Gunicorn..."
exec gunicorn -c gunicorn_conf.py app.bootstrap.main:app
