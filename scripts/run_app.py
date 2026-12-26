"""
Abre o SAA29 neste computador.

    python scripts/run_app.py            # banco em uso, http://127.0.0.1:8000
    python scripts/run_app.py --teste    # banco de teste das duas oficinas, porta 8001
"""
import os
import sys
import uvicorn
from dotenv import load_dotenv

if __name__ == "__main__":
    # Garante que as vars do .env sejam carregadas (especialmente para o Uvicorn ler)
    load_dotenv()

    # Adiciona o diretório atual ao sys.path para que o uvicorn encontre o módulo 'app'
    sys.path.insert(0, os.getcwd())

    teste = "--teste" in sys.argv[1:]
    if teste:
        from scripts.oficinas.ambiente import ambiente_teste, banco_de
        if not banco_de().is_file():
            sys.exit("Ainda não há banco de teste. Crie com: python -m scripts.oficinas.banco_teste")
        # Vale mais que o .env: banco e anexos de teste, sem envio ao R2.
        os.environ.update(ambiente_teste())

    # O banco padrão é o da aplicação (Settings.database_url): sem DATABASE_URL,
    # um padrão próprio aqui abriria um banco diferente do usado por migrations e seeds.
    from app.bootstrap.config import get_settings
    print(f"Iniciando SAA29 com DATABASE_URL: {get_settings().database_url}")
    if teste:
        print("BANCO DE TESTE das duas oficinas: nada do que for feito aqui vai para o banco em uso.")

    uvicorn.run(
        "app.bootstrap.main:app",
        host="127.0.0.1",
        port=8001 if teste else 8000,
        reload=True
    )
