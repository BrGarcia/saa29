"""
app/shared/middleware/security.py
Middleware para injeção de headers de segurança globais (SEC-04).
"""

from starlette.datastructures import MutableHeaders
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from app.bootstrap.config import get_settings

# Visualizador do PDF.js oficial, aberto numa moldura pelas páginas de manuais.
VISUALIZADOR_PDF = "/static/vendor/pdfjs/web/viewer.html"


def _aceita_moldura_propria(request: Request) -> bool:
    """Páginas que o próprio SAA29 abre dentro de uma moldura (ADR-006).

    São as telas de manuais (lado a lado), o visualizador de PDF e a tela de
    login quando ela só renova a sessão para voltar a um manual. Todo o resto
    continua proibido em moldura.
    """
    caminho = request.url.path
    if caminho == "/login":
        caminho = request.query_params.get("voltar", "")
    return caminho in ("/manuais", VISUALIZADOR_PDF) or caminho.startswith(("/manuais/", "/manuais?"))


def aplicar_headers_seguranca(headers: MutableHeaders, moldura_propria: bool = False) -> None:
    """Aplica os headers de segurança a uma resposta.

    Função à parte porque o erro 500 é respondido fora de todos os middlewares:
    o handler genérico (`shared/core/exceptions.py`) precisa chamá-la direto.
    """
    # Previne MIME-sniffing attacks
    headers["X-Content-Type-Options"] = "nosniff"

    # Previne clickjacking. SAMEORIGIN só aceita moldura do próprio SAA29.
    headers["X-Frame-Options"] = "SAMEORIGIN" if moldura_propria else "DENY"

    # Legacy XSS protection (newer: use CSP)
    headers["X-XSS-Protection"] = "1; mode=block"

    # Content Security Policy (Ajustada para permitir Google Fonts, R2 storage e banner styles)
    headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "script-src 'self'; "
        "img-src 'self' data: https://*.r2.cloudflarestorage.com; "
        "connect-src 'self' https://*.r2.cloudflarestorage.com; "
        "frame-src 'self' https://*.r2.cloudflarestorage.com; "
        # Delta do viewer de PDF do módulo publicacoes (M1): o PDF.js
        # vendorizado instancia o worker via `new Worker(workerSrc, {type:
        # "module"})` apontando para um arquivo same-origin
        # (`/static/js/pdfjs/pdf.worker.min.mjs`), nunca um Blob — por
        # isso `'self'` basta, sem precisar de `blob:`. Sem `worker-src`
        # explícito o worker cairia no fallback de `default-src 'self'`,
        # que já cobriria o mesmo caso; a diretiva foi tornada explícita
        # para não depender desse fallback caso `default-src` mude no
        # futuro. Ver docs/methodology/CSP.md.
        "worker-src 'self';"
    )

    # Referrer Policy & Permissions Policy (Melhorias de segurança adicionais)
    headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    # camera=(self): o mobile usa <input type="file" capture="environment">
    # (RF-M21/RF-M22, docs/backlog/modulo_mobile/01_especificacao_mobile.md)
    # para anexar foto de pane pela câmera do aparelho — bloqueado com
    # camera=() em alguns navegadores mesmo sem uso da API getUserMedia.
    headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=(), payment=()"
    headers["X-Permitted-Cross-Domain-Policies"] = "none"

    # HSTS em produção (se usando HTTPS)
    settings = get_settings()
    if settings.app_env == "production" or settings.force_secure_cookies:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains; preload"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Adiciona headers de segurança globais:
    - X-Content-Type-Options: nosniff (previne MIME-sniffing)
    - X-Frame-Options: DENY (previne clickjacking); SAMEORIGIN só nas telas de manuais
    - X-XSS-Protection: 1; mode=block (legacy XSS protection)
    - Content-Security-Policy: CSP robusta (Zero Inline Scripts)
    - Strict-Transport-Security: enable HSTS em produção
    """
    
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        aplicar_headers_seguranca(response.headers, _aceita_moldura_propria(request))
        return response
