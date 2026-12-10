self.addEventListener('install',e=>e.waitUntil(self.skipWaiting()));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('radar-auto-moto-'))await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('push',event=>{let data={};try{data=event.data.json()}catch(e){}event.waitUntil(self.registration.showNotification(data.title||'Radar Auto Moto',{body:data.body||'Consulte ton radar.',icon:'./icon-192.png',tag:data.tag||'radar-daily',data:{url:self.registration.scope}}));});
self.addEventListener('notificationclick',event=>{event.notification.close();event.waitUntil(self.clients.openWindow(event.notification.data?.url||self.registration.scope));});
