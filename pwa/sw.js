const CACHE = 'radar-auto-moto-v4';
const HOME = new URL('./index.html', self.registration.scope).href;
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(['./index.html','./manifest.json','./icon-192.png','./icon-512.png','./apple-touch-icon.png'])).then(() => self.skipWaiting()));
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k.startsWith('radar-auto-moto-') && k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.origin !== self.location.origin || !url.href.startsWith(self.registration.scope)) return;
  if (event.request.mode === 'navigate' && (url.pathname === new URL(self.registration.scope).pathname || url.pathname === new URL(HOME).pathname)) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE);
      try {
        const response = await fetch(event.request, {cache:'no-store'});
        if (!response.ok) throw new Error('HTTP '+response.status);
        await cache.put(HOME,response.clone());
        return response;
      } catch (_) {
        return (await cache.match(HOME)) || new Response('Radar indisponible hors connexion.', {headers:{'Content-Type':'text/plain; charset=utf-8'}});
      }
    })());
  }
});

self.addEventListener('push',event=>{let data={};try{data=event.data.json()}catch(e){}event.waitUntil(self.registration.showNotification(data.title||'Radar Auto Moto',{body:data.body||'Consulte ton radar.',icon:'./icon-192.png',tag:data.tag||'radar-daily',data:{url:data.personal?new URL("preferences.html",self.registration.scope).href:self.registration.scope}}));});
self.addEventListener('notificationclick',event=>{event.notification.close();event.waitUntil(self.clients.openWindow(event.notification.data?.url||self.registration.scope));});
