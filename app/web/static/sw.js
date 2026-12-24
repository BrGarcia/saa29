// SAA29 Service Worker para PWA Mobile
const CACHE_NAME = 'saa29-mobile-v4';
const ASSETS_TO_CACHE = [
  '/static/css/index.css',
  '/static/css/mobile.css',
  '/static/js/app.js',
  '/static/js/mobile/app_mobile.js',
  '/static/manifest.json'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(ASSETS_TO_CACHE))
      // Sem isto, um SW novo instalado fica "waiting" até todas as abas
      // controladas pelo antigo fecharem — a home de um app de pátio fica
      // aberta o dia todo, então uma troca de CSS/JS nunca chegava a
      // aparecer sem o usuário limpar dados do site manualmente. Achado
      // real: precache de mobile.css continuou servindo classes antigas
      // (.mobile-stats/.mobile-filter-pill inexistentes) mesmo depois do
      // arquivo já ter sido reescrito no servidor.
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys
        .filter((key) => key.startsWith('saa29-mobile-') && key !== CACHE_NAME)
        .map((key) => caches.delete(key))
    )).then(() => {
      // Até a versão 1.5 o registro valia para o site inteiro e controlava
      // também o computador. O navegador atualiza esse registro antigo para
      // este arquivo, que então se remove. Não dá para fazer isso no app.js:
      // o registro antigo entregava o app.js velho, do próprio cache (LC-97).
      if (new URL(self.registration.scope).pathname === '/') {
        return self.registration.unregister();
      }
      return self.clients.claim();
    })
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);
  const isStaticAsset = request.method === 'GET' && url.origin === self.location.origin && (
    url.pathname.startsWith('/static/') || url.pathname === '/manifest.json'
  );

  // O resto segue direto pelo navegador. Repassar com fetch() daqui submeteria
  // a fonte do Google ao connect-src da CSP, que não a autoriza (LC-13).
  if (!isStaticAsset) return;

  // Rede primeiro: o cache só vale sem conexão. Com o cache primeiro, o
  // celular mantinha telas antigas até alguém trocar CACHE_NAME (LC-96).
  event.respondWith(
    fetch(request).catch(() => caches.match(request).then((r) => r || Response.error()))
  );
});
