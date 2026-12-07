{% load static %}/* Service worker de Dulces. Generado por core.views.service_worker (versión {{ version }}). */
self.PWA_URLS = {
  csrf: "{% url 'core:csrf' %}",
  sincronizar: "{% url 'ventas:sincronizar_pedido' %}"
};
const PUSH_CLAVE = "{% url 'core:push_clave' %}";
const PUSH_SUSCRIBIR = "{% url 'core:push_suscribir' %}";
importScripts("{% static 'pwa/pwa-core.js' %}");

const CACHE = 'dulces-v{{ version }}';
const OFFLINE_URL = "{% url 'core:offline' %}";
const CATALOGO_URL = "{% url 'productos:catalogo' %}";
const CARRITO_URL = "{% url 'ventas:ver_carrito' %}";
const API_CATALOGO = "{% url 'core:api_catalogo' %}";
const ICONO = "{% static 'pwa/icons/icon192.png' %}";
const PRECACHE = [
  OFFLINE_URL, CATALOGO_URL, ICONO,
  "{% static 'pwa/pwa-core.js' %}", "{% static 'pwa/pwa.js' %}",
  "{% static 'pwa/toolbar.js' %}", "{% static 'pwa/toolbar.css' %}",
  "{% static 'pwa/icons/icon512.png' %}"
];
// Nunca se interceptan ni se guardan en caché: zona del propietario, admin y APIs de sesión.
const EXCLUIDAS = ['/propietario/', '/admin/', '/sw.js', "{% url 'core:csrf' %}", "{% url 'ventas:sincronizar_pedido' %}"];
const PAGINAS_CACHEABLES = [CATALOGO_URL, CARRITO_URL];
const CDN = ['cdn.jsdelivr.net'];

/* ---------- Ciclo de vida ---------- */

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await Promise.all(PRECACHE.map((u) => cache.add(new Request(u, { cache: 'reload' })).catch(() => {})));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const claves = await caches.keys();
    await Promise.all(claves.filter((k) => k.startsWith('dulces-') && k !== CACHE).map((k) => caches.delete(k)));
    await self.clients.claim();
    await AppPedidos.actualizarBadge();
  })());
});

/* ---------- Estrategias de caché ---------- */

async function paginaRedPrimero(req) {
  const cache = await caches.open(CACHE);
  const path = new URL(req.url).pathname;
  try {
    const res = await fetch(req);
    if (res.ok && !res.redirected && PAGINAS_CACHEABLES.includes(path)) cache.put(path, res.clone());
    return res;
  } catch (e) {
    return (await cache.match(path)) || (await cache.match(OFFLINE_URL)) || Response.error();
  }
}

async function redPrimero(req) {
  const cache = await caches.open(CACHE);
  try {
    const res = await fetch(req);
    if (res.ok) cache.put(req, res.clone());
    return res;
  } catch (e) {
    return (await cache.match(req)) || Response.error();
  }
}

async function staleWhileRevalidate(event) {
  const cache = await caches.open(CACHE);
  const cacheado = await cache.match(event.request);
  const red = fetch(event.request).then((res) => { if (res.ok) cache.put(event.request, res.clone()); return res; }).catch(() => null);
  if (cacheado) { event.waitUntil(red); return cacheado; }
  return (await red) || Response.error();
}

async function cacheFirstCdn(req) {
  const cache = await caches.open(CACHE);
  const cacheado = await cache.match(req);
  if (cacheado) return cacheado;
  const res = await fetch(req);
  if (res.ok || res.type === 'opaque') cache.put(req, res.clone());
  return res;
}

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin === self.location.origin) {
    if (EXCLUIDAS.some((p) => url.pathname.startsWith(p))) return;
    if (req.mode === 'navigate') return event.respondWith(paginaRedPrimero(req));
    if (url.pathname === API_CATALOGO) return event.respondWith(redPrimero(req));
    if (url.pathname.startsWith('/static/') || url.pathname.startsWith('/media/')) return event.respondWith(staleWhileRevalidate(event));
  } else if (CDN.includes(url.hostname)) {
    event.respondWith(cacheFirstCdn(req));
  }
});

/* ---------- Notificaciones ---------- */

async function notificar(titulo, cuerpo, url, tag) {
  if (self.Notification?.permission !== 'granted') return;
  const ventanas = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
  if (ventanas.some((w) => w.visibilityState === 'visible')) return; // la app está a la vista
  await self.registration.showNotification(titulo, {
    body: cuerpo, icon: ICONO, badge: ICONO, tag: tag || 'dulces', data: { url: url || CATALOGO_URL },
  });
}

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const destino = (event.notification.data && event.notification.data.url) || CATALOGO_URL;
  event.waitUntil((async () => {
    const ventanas = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    if (ventanas.length) { await ventanas[0].focus(); return ventanas[0].navigate ? ventanas[0].navigate(destino) : undefined; }
    return self.clients.openWindow(destino);
  })());
});

async function avisarClientes(msg) {
  const ventanas = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
  ventanas.forEach((w) => w.postMessage(msg));
}

/* ---------- Background Sync: pedidos hechos sin conexión ---------- */

self.addEventListener('sync', (event) => {
  if (event.tag === 'sync-pedidos') event.waitUntil(procesarPedidos());
});

async function procesarPedidos() {
  const r = await AppPedidos.enviarPendientes();
  await AppPedidos.actualizarBadge();
  await avisarClientes({ tipo: 'pedidos-actualizados' });
  if (r.enviados.length === 1) {
    await notificar('Pedido registrado ✅', `Tu pedido #${r.enviados[0].venta_id} ya se registró.`, r.enviados[0].url, 'pedido');
  } else if (r.enviados.length > 1) {
    await notificar('Pedidos registrados ✅', `Se registraron ${r.enviados.length} pedidos.`, CATALOGO_URL, 'pedido');
  }
  if (r.rechazados.length) {
    await notificar('Pedido no completado', r.rechazados[0].error, CARRITO_URL, 'pedido-error');
  }
  // Rechazar la promesa hace que el navegador reintente más tarde.
  if (r.errores > 0) throw new Error('Quedaron pedidos pendientes; se reintentará.');
}

/* ---------- Periodic Background Sync: catálogo al día ---------- */

self.addEventListener('periodicsync', (event) => {
  if (event.tag === 'actualizar-catalogo') event.waitUntil(revisarCatalogo());
});

async function revisarCatalogo() {
  const res = await fetch(API_CATALOGO, { cache: 'no-store' });
  if (!res.ok) return;
  const cache = await caches.open(CACHE);
  await cache.put(API_CATALOGO, res.clone());
  const { productos } = await res.json();

  try {
    const pag = await fetch(CATALOGO_URL, { cache: 'reload' });
    if (pag.ok && !pag.redirected) await cache.put(CATALOGO_URL, pag);
  } catch (e) { /* se conserva la copia anterior */ }

  await Promise.all(productos.filter((p) => p.foto).map(async (p) => {
    try {
      if (await cache.match(p.foto)) return;
      const img = await fetch(p.foto);
      if (img.ok) await cache.put(p.foto, img);
    } catch (e) { /* imagen no disponible */ }
  }));

  const ids = productos.map((p) => p.id);
  const previos = await AppDB.getMeta('catalogo_ids');
  await AppDB.setMeta('catalogo_ids', ids);
  if (previos) {
    const nuevos = productos.filter((p) => !previos.includes(p.id));
    if (nuevos.length) {
      const cuerpo = nuevos.length === 1 ? `Llegó ${nuevos[0].nombre}.` : `Hay ${nuevos.length} dulces nuevos en el catálogo.`;
      await notificar('🍬 Novedades en Dulces', cuerpo, CATALOGO_URL, 'catalogo-nuevo');
    }
  }
}

/* ---------- Background Fetch: catálogo completo para uso sin conexión ---------- */

self.addEventListener('backgroundfetchsuccess', (event) => {
  const bg = event.registration;
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    const registros = await bg.matchAll();
    await Promise.all(registros.map(async (r) => {
      const res = await r.responseReady;
      if (res.ok) await cache.put(r.request, res);
    }));
    await event.updateUI({ title: 'Catálogo listo para usar sin conexión' });
    await notificar('Catálogo descargado', 'Ya puedes ver los dulces sin conexión.', CATALOGO_URL, 'catalogo-descargado');
  })());
});

self.addEventListener('backgroundfetchfail', (event) => {
  event.waitUntil(event.updateUI({ title: 'No se pudo descargar el catálogo' }));
});

self.addEventListener('backgroundfetchclick', (event) => {
  event.waitUntil(self.clients.openWindow(CATALOGO_URL));
});

/* ---------- Web Push: avisos enviados por el servidor ---------- */

self.addEventListener('push', (event) => {
  let d = {};
  try { d = event.data ? event.data.json() : {}; } catch (e) { d = { body: event.data ? event.data.text() : '' }; }
  // Los navegadores exigen mostrar siempre una notificación al recibir un push.
  event.waitUntil(self.registration.showNotification(d.title || 'Dulces', {
    body: d.body || '', icon: ICONO, badge: ICONO,
    tag: d.tag || 'dulces', data: { url: d.url || CATALOGO_URL },
  }));
});

function claveABytes(b64) {
  const relleno = '='.repeat((4 - (b64.length % 4)) % 4);
  const raw = atob((b64 + relleno).replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
}

// El navegador renovó o invalidó la suscripción: se vuelve a suscribir y se avisa al servidor.
self.addEventListener('pushsubscriptionchange', (event) => {
  event.waitUntil((async () => {
    try {
      const { clave } = await (await fetch(PUSH_CLAVE, { cache: 'no-store' })).json();
      const sub = await self.registration.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: claveABytes(clave) });
      const token = await AppPedidos.obtenerCsrf();
      await fetch(PUSH_SUSCRIBIR, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token },
        body: JSON.stringify(sub),
      });
    } catch (e) { /* se reintentará en la próxima visita */ }
  })());
});
