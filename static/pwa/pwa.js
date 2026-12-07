// Lado página de la PWA: registro del SW, Background Sync, Periodic Sync,
// Background Fetch, notificaciones y aviso de estado.
(function () {
  const U = window.PWA_URLS;
  const esStaff = document.body.dataset.staff === '1';
  const SYNC_TAG = 'sync-pedidos';
  const PERIODIC_TAG = 'actualizar-catalogo';
  const FETCH_ID = 'catalogo-offline';
  let reg = null;

  const PWA = window.PWA = {
    disponible: 'serviceWorker' in navigator && 'indexedDB' in window,
    soporte: {},
  };
  if (!PWA.disponible) return;

  /* ---------- Aviso de estado (conexión + pedidos pendientes) ---------- */

  const pill = document.createElement('div');
  pill.className = 'position-fixed bottom-0 end-0 m-3 px-3 py-2 rounded-pill shadow bg-dark text-white small';
  // (No usar d-flex ni [hidden]: la clase de Bootstrap lleva !important y anularía el atributo.)
  pill.style.cssText = 'z-index:1080;display:none;align-items:center;gap:.5rem';
  document.body.append(pill);

  async function pintar() {
    const pend = (await AppDB.listar()).filter((p) => p.estado === 'pendiente').length;
    pill.replaceChildren();
    const partes = [];
    if (!navigator.onLine) partes.push('📴 Sin conexión');
    if (pend) partes.push(`⏳ ${pend} pedido${pend > 1 ? 's' : ''} por enviar`);
    pill.style.display = partes.length === 0 ? 'none' : 'flex';
    if (window.Toolbar) Toolbar.setPendientes(pend);
    pill.append(partes.join(' · '));
    if (pend && navigator.onLine) {
      const b = document.createElement('button');
      b.className = 'btn btn-sm btn-light py-0';
      b.textContent = 'Reintentar';
      b.onclick = () => PWA.registrarSync();
      pill.append(b);
    }
  }

  /* ---------- Background Sync ---------- */

  PWA.registrarSync = async function () {
    await AppPedidos.actualizarBadge();
    if (reg && 'sync' in reg) {
      try { await reg.sync.register(SYNC_TAG); await pintar(); return; } catch (e) { /* respaldo */ }
    }
    if (navigator.onLine) await volcarCola();   // respaldo sin Background Sync
    await pintar();
  };

  async function volcarCola() {
    await AppPedidos.enviarPendientes();
    await AppPedidos.actualizarBadge();
    await revisarResultados();
  }

  // Guarda el pedido primero (nunca se pierde) y luego intenta enviarlo.
  PWA.enviarPedido = async function (datos) {
    const pedido = { ...datos, id: crypto.randomUUID(), creado: new Date().toISOString(), estado: 'pendiente' };
    await AppDB.guardar(pedido);
    await AppPedidos.actualizarBadge();
    if (navigator.onLine) { try { await AppPedidos.enviarPendientes(); } catch (e) { /* queda en cola */ } }
    const final = (await AppDB.listar()).find((p) => p.id === pedido.id);
    if (final.estado === 'sincronizado') { await AppDB.eliminar(final.id); await AppPedidos.actualizarBadge(); return { estado: 'enviado', url: final.url }; }
    if (final.estado === 'rechazado') { await AppDB.eliminar(final.id); await AppPedidos.actualizarBadge(); return { estado: 'rechazado', error: final.error }; }
    await PWA.registrarSync();
    return { estado: 'en-cola' };
  };

  // Muestra lo que el service worker resolvió mientras la app estaba cerrada.
  async function revisarResultados() {
    const todos = await AppDB.listar();
    const contenedor = document.querySelector('.container.py-4');
    for (const p of todos.filter((x) => x.estado !== 'pendiente')) {
      const alerta = document.createElement('div');
      alerta.className = `alert alert-${p.estado === 'sincronizado' ? 'success' : 'danger'} alert-dismissible fade show`;
      if (p.estado === 'sincronizado') {
        alerta.append(`Tu pedido de ${p.nombre} se registró. `);
        const a = document.createElement('a'); a.href = p.url; a.textContent = 'Ver comprobante';
        alerta.append(a);
      } else {
        alerta.append(`Tu pedido de ${p.nombre} no se pudo completar: ${p.error}`);
      }
      const x = document.createElement('button');
      x.type = 'button'; x.className = 'btn-close'; x.dataset.bsDismiss = 'alert';
      alerta.append(x);
      contenedor?.prepend(alerta);
      await AppDB.eliminar(p.id);
    }
    await pintar();
  }

  /* ---------- Notificaciones y Web Push ---------- */

  function claveABytes(b64) {
    const relleno = '='.repeat((4 - (b64.length % 4)) % 4);
    const raw = atob((b64 + relleno).replace(/-/g, '+').replace(/_/g, '/'));
    return Uint8Array.from(raw, (c) => c.charCodeAt(0));
  }

  // Suscribe este navegador al push y registra la suscripción en el servidor.
  // Devuelve 'activo' | 'sin-permiso' | 'no-configurado' | 'no-soportado' | 'error'.
  PWA.suscribirPush = async function () {
    if (!reg || !('pushManager' in reg) || !('Notification' in window)) return 'no-soportado';
    if (Notification.permission !== 'granted') return 'sin-permiso';
    try {
      const r = await fetch(U.pushClave, { cache: 'no-store' });
      if (!r.ok) return 'no-configurado';
      const { clave } = await r.json();
      let sub = await reg.pushManager.getSubscription();
      if (!sub) {
        sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: claveABytes(clave) });
      }
      const token = await AppPedidos.obtenerCsrf();
      const res = await fetch(U.pushSuscribir, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token },
        body: JSON.stringify(sub),
      });
      return res.ok ? 'activo' : 'error';
    } catch (e) {
      console.warn('No se pudo suscribir al push:', e);
      return 'error';
    }
  };

  // Pide permiso (hay que llamarla desde un gesto del usuario) y suscribe al push.
  PWA.pedirNotificaciones = async function () {
    if (!('Notification' in window)) return 'no-soportado';
    if (Notification.permission === 'default') {
      try { await Notification.requestPermission(); } catch (e) { /* ignorar */ }
    }
    const estado = await PWA.suscribirPush();
    campana();
    return estado;
  };

  // Estado del botón 🔔 de la barra de herramientas (toolbar.js).
  async function campana() {
    if (!window.Toolbar) return;
    let estado = 'no-disponible';
    let ayuda = 'Notificaciones no disponibles en este navegador';
    try {
      if (reg && 'pushManager' in reg && 'Notification' in window) {
        if (Notification.permission === 'denied') {
          ayuda = 'Notificaciones bloqueadas en el navegador';
        } else if ((await fetch(U.pushClave, { cache: 'no-store' })).ok) {
          const sub = await reg.pushManager.getSubscription();
          estado = sub && Notification.permission === 'granted' ? 'activo' : 'inactivo';
          ayuda = undefined;
        } else {
          ayuda = 'Las notificaciones push no están configuradas en el servidor';
        }
      }
    } catch (e) { /* se queda como no disponible */ }
    Toolbar.setNotif(estado, ayuda);
  }

  // Acción del botón 🔔 (es un gesto del usuario, así que puede pedir permiso).
  PWA.accionNotificaciones = async function () {
    if (!('Notification' in window)) { Toolbar.toast('Tu navegador no admite notificaciones'); return; }
    if (Notification.permission === 'denied') {
      Toolbar.toast('Están bloqueadas: actívalas en la configuración del sitio (candado de la barra de direcciones)');
      return;
    }
    const sub = reg && (await reg.pushManager.getSubscription());
    if (sub && Notification.permission === 'granted') { Toolbar.toast('Las notificaciones ya están activas 🔔'); return; }
    const e = await PWA.pedirNotificaciones();
    Toolbar.toast(e === 'activo' ? 'Notificaciones activadas ✅' : 'No se pudieron activar (' + e + ')');
  };

  /* ---------- Periodic Background Sync ---------- */

  async function registrarPeriodicSync() {
    if (esStaff || !('periodicSync' in reg)) return;
    try {
      const permiso = await navigator.permissions.query({ name: 'periodic-background-sync' });
      if (permiso.state !== 'granted') return;
      await reg.periodicSync.register(PERIODIC_TAG, { minInterval: 24 * 60 * 60 * 1000 });
      PWA.soporte.periodic = true;
    } catch (e) { /* no disponible */ }
  }

  /* ---------- Background Fetch: catálogo para uso sin conexión ---------- */

  PWA.descargarCatalogo = async function (alProgreso) {
    if (!reg || !('backgroundFetch' in reg)) throw new Error('Tu navegador no admite descargas en segundo plano.');
    const datos = await (await fetch(U.apiCatalogo)).json();
    const urls = [...new Set([U.catalogo, U.apiCatalogo, ...datos.productos.map((p) => p.foto).filter(Boolean)])];
    const previa = await reg.backgroundFetch.get(FETCH_ID);
    if (previa) previa.abort();
    const bg = await reg.backgroundFetch.fetch(FETCH_ID, urls, {
      title: 'Descargando catálogo de dulces',
      icons: [{ src: U.icono, sizes: '192x192', type: 'image/png' }],
    });
    bg.addEventListener('progress', () => {
      if (alProgreso) alProgreso(bg.downloaded, bg.downloadTotal, bg.result, urls.length);
    });
    return bg;
  };

  /* ---------- Arranque ---------- */

  addEventListener('online', () => { pintar(); if (!reg || !('sync' in reg)) volcarCola(); });
  addEventListener('offline', pintar);

  navigator.serviceWorker.addEventListener('message', (e) => {
    if (e.data && e.data.tipo === 'pedidos-actualizados') revisarResultados();
  });

  window.addEventListener('load', async () => {
    try {
      // El registro lo hace base.html (para que PWABuilder lo detecte); aquí solo se espera.
      await (window.PWA_SW || navigator.serviceWorker.register(U.sw, { scope: '/', updateViaCache: 'none' }));
      reg = await navigator.serviceWorker.ready;
    } catch (e) { console.warn('Service worker no registrado:', e); return; }
    PWA.soporte = { sync: 'sync' in reg, backgroundFetch: 'backgroundFetch' in reg, periodic: false };
    PWA.reg = reg;
    document.dispatchEvent(new Event('pwa-lista'));
    // Renueva la suscripción en el servidor (por si cambió o se borró la base).
    if ('Notification' in window && Notification.permission === 'granted') await PWA.suscribirPush();
    campana();
    if (!esStaff) {
      await registrarPeriodicSync();
      await revisarResultados();
      await AppPedidos.actualizarBadge();
      if (!('sync' in reg) && navigator.onLine) volcarCola();
    }
    pintar();
  });
})();
