
import os
import sys
import uvicorn
from dotenv import load_dotenv

if __name__ == "__main__":
    # Garante que as vars do .env sejam carregadas (especialmente para o Uvicorn ler)
    load_dotenv()
    
    # Adiciona o diretório atual ao sys.path para que o uvicorn encontre o módulo 'app'
    sys.path.insert(0, os.getcwd())
    
    # O banco padrão é o da aplicação (Settings.database_url): sem DATABASE_URL,
    # um padrão próprio aqui abriria um banco diferente do usado por migrations e seeds.
    from app.bootstrap.config import get_settings
    print(f"Iniciando SAA29 com DATABASE_URL: {get_settings().database_url}")
    
    uvicorn.run(
        "app.bootstrap.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )
