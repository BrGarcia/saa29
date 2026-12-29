"""
app/pages/router.py
Rotas do Frontend (Jinja2 Templates). Servindo o MVP de Interface.
"""

from urllib.parse import urlencode

from fastapi import APIRouter, Request, Depends
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.bootstrap.config import get_settings
from app.bootstrap.dependencies import get_current_user, AdminRequired

router = APIRouter(tags=["Frontend"])

# Diretório base dos templates (raiz do repositório)
templates = Jinja2Templates(directory="app/web/templates")
templates.env.globals["limite_anexo_mb"] = lambda: get_settings().max_upload_size_mb


@router.get("/", include_in_schema=False)
async def root_page():
    """Redireciona a raiz para o Dashboard (página principal do sistema)."""
    return RedirectResponse(url="/dashboard", status_code=307)


@router.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
async def dashboard_page(request: Request, _=Depends(get_current_user)):
    """Dashboard Central — página inicial do sistema para todos os perfis."""
    return templates.TemplateResponse("dashboard.html", {"request": request})


@router.get("/login", response_class=HTMLResponse, include_in_schema=False)
async def login_page(request: Request):
    """Renderiza a tela de Login."""
    return templates.TemplateResponse("login.html", {"request": request})


@router.get("/sw.js", include_in_schema=False)
async def mobile_service_worker():
    """Serve o Service Worker mobile na raiz do site (`/sw.js`, não
    `/static/sw.js`) — declarado neste router (sem prefixo), não em
    `mobile_router.py` (prefixo `/m`), porque `app_mobile.js` registra
    `navigator.serviceWorker.register('/sw.js', { scope: '/m/' })` (achado #2,
    docs/backlog/modulo_mobile/01_especificacao_mobile.md).

    Sem `Depends(get_current_user)`: o SW precisa registrar mesmo antes do
    login. O alcance (`/m/`) é pedido no registro. O header continua
    em `/` porque, com um valor menor, o navegador recusaria atualizar os
    registros antigos, feitos para o site inteiro (LC-97).
    """
    return FileResponse(
        "app/web/static/sw.js",
        media_type="text/javascript",
        headers={"Service-Worker-Allowed": "/"},
    )


@router.get("/panes", response_class=HTMLResponse, include_in_schema=False)
async def list_panes_page(request: Request, _=Depends(get_current_user)):
    """Renderiza a listagem de panes."""
    return templates.TemplateResponse("panes/lista.html", {"request": request})


@router.get("/panes/{pane_id}/detalhes", response_class=HTMLResponse, include_in_schema=False)
async def detail_pane_page(request: Request, pane_id: str, _=Depends(get_current_user)):
    """Renderiza a visualização detalhada de uma pane."""
    return templates.TemplateResponse("panes/detalhe.html", {"request": request, "pane_id": pane_id})


@router.get("/frota", response_class=HTMLResponse, include_in_schema=False)
async def frota_page(request: Request, _=Depends(get_current_user)):
    """Visualização da Gestão de Frota Aeronaves"""
    return templates.TemplateResponse("aeronaves.html", {"request": request})


@router.get("/efetivo", response_class=HTMLResponse, include_in_schema=False)
async def efetivo_page(request: Request, _=Depends(get_current_user)):
    """Visualização da Gestão de Usuários e Efetivo (Militares) - Consulta livre, edição restrita"""
    return templates.TemplateResponse("efetivo.html", {"request": request})


@router.get("/inventario", response_class=HTMLResponse, include_in_schema=False)
async def inventario_page(request: Request, _=Depends(get_current_user)):
    """Visualização do Inventário de Equipamentos por Aeronave"""
    return templates.TemplateResponse("inventario.html", {"request": request})


@router.get("/inspecoes", response_class=HTMLResponse, include_in_schema=False)
async def inspecoes_page(request: Request, _=Depends(get_current_user)):
    """Módulo de Inspeções"""
    return templates.TemplateResponse("inspecoes/lista.html", {"request": request})


@router.get("/inspecoes/{id}/detalhes", response_class=HTMLResponse, include_in_schema=False)
async def detalhe_inspecao_page(request: Request, id: str, _=Depends(get_current_user)):
    """Visualização detalhada de uma inspeção."""
    return templates.TemplateResponse("inspecoes/detalhe.html", {"request": request, "inspecao_id": id})


@router.get("/vencimentos", response_class=HTMLResponse, include_in_schema=False)
async def vencimentos_page(request: Request, _=Depends(get_current_user)):
    """Visualização do Controle de Vencimentos da Frota"""
    return templates.TemplateResponse("vencimentos.html", {"request": request})


@router.get("/pedidos", response_class=HTMLResponse, include_in_schema=False)
async def pedidos_page(request: Request, _=Depends(get_current_user)):
    """Central de Pedidos — ciclo de vida administrativo dos pedidos de reposição."""
    return templates.TemplateResponse("pedidos.html", {"request": request})


@router.get("/encarregado", response_class=HTMLResponse, include_in_schema=False)
async def encarregado_page(request: Request, _=Depends(get_current_user)):
    """Ciência de Alterações — consolida panes/inspeções/inventário/vencimentos
    pendentes de transcrição para o SILOMS (feature_encarregado_ciencia.md)."""
    return templates.TemplateResponse("encarregado.html", {"request": request})


@router.get("/calendario", response_class=HTMLResponse, include_in_schema=False)
async def calendario_page(request: Request, _=Depends(get_current_user)):
    """Calendario operacional do SAA29."""
    return templates.TemplateResponse("calendario.html", {"request": request})


@router.get("/publicacoes", include_in_schema=False)
@router.get("/publicacoes/viewer/{resto:path}", include_in_schema=False)
@router.get("/publicacoes/manuais/{resto:path}", include_in_schema=False)
@router.get("/m/publicacoes", include_in_schema=False)
async def endereco_antigo_dos_manuais(q: str = ""):
    """Links guardados do módulo anterior levam aos manuais novos."""
    busca = f"/busca?{urlencode({'q': q})}" if q else ""
    return RedirectResponse(url="/manuais" + busca, status_code=307)


@router.get("/publicacoes/avulsas", response_class=HTMLResponse, include_in_schema=False)
async def publicacoes_avulsas_page(request: Request, _=Depends(get_current_user)):
    """Busca e cadastro de BO, BS, NPO e BT."""
    return templates.TemplateResponse("publicacoes/avulsas.html", {"request": request})


@router.get("/configuracoes", response_class=HTMLResponse, include_in_schema=False)
async def configuracoes_page(request: Request, _: AdminRequired):
    """Página de Configurações do Sistema - Admin"""
    return templates.TemplateResponse("configuracoes.html", {"request": request})


