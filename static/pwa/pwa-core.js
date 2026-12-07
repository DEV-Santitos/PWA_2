// Cola de pedidos (IndexedDB) y envío al servidor. Lo usan la página y el service worker.
// Requiere que antes se defina self.PWA_URLS = { csrf, sincronizar }.
(function (g) {
  const U = g.PWA_URLS;
  let dbPromise;

  function abrir() {
    if (dbPromise) return dbPromise;
    dbPromise = new Promise((resolve, reject) => {
      const req = indexedDB.open('dulces-pwa', 1);
      req.onupgradeneeded = () => {
        req.result.createObjectStore('pedidos', { keyPath: 'id' });
        req.result.createObjectStore('meta', { keyPath: 'clave' });
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
    return dbPromise;
  }

  async function tx(store, modo, fn) {
    const db = await abrir();
    return new Promise((resolve, reject) => {
      const t = db.transaction(store, modo);
      const r = fn(t.objectStore(store));
      t.oncomplete = () => resolve(r && 'result' in r ? r.result : undefined);
      t.onerror = t.onabort = () => reject(t.error);
    });
  }

  const AppDB = {
    guardar: (p) => tx('pedidos', 'readwrite', (s) => s.put(p)),
    eliminar: (id) => tx('pedidos', 'readwrite', (s) => s.delete(id)),
    listar: async () => ((await tx('pedidos', 'readonly', (s) => s.getAll())) || [])
      .sort((a, b) => a.creado.localeCompare(b.creado)),
    actualizar: async (id, cambios) => {
      const db = await abrir();
      return new Promise((resolve, reject) => {
        const t = db.transaction('pedidos', 'readwrite');
        const s = t.objectStore('pedidos');
        const get = s.get(id);
        get.onsuccess = () => { if (get.result) s.put({ ...get.result, ...cambios }); };
        t.oncomplete = () => resolve();
        t.onerror = () => reject(t.error);
      });
    },
    getMeta: async (k) => { const m = await tx('meta', 'readonly', (s) => s.get(k)); return m ? m.valor : undefined; },
    setMeta: (k, v) => tx('meta', 'readwrite', (s) => s.put({ clave: k, valor: v })),
  };

  async function obtenerCsrf() {
    const r = await fetch(U.csrf, { cache: 'no-store', credentials: 'same-origin' });
    if (!r.ok) throw new Error('csrf ' + r.status);
    return (await r.json()).token;
  }

  // 'ok' | 'rechazado' (no reintentar). Lanza si hay que reintentar (red, 5xx, 408, 429).
  async function enviarUno(p) {
    const token = await obtenerCsrf();
    const res = await fetch(U.sincronizar, {
      method: 'POST', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token },
      body: JSON.stringify({
        client_uuid: p.id, nombre: p.nombre, metodo_pago: p.metodo_pago,
        metodo_pago_otro: p.metodo_pago_otro, items: p.items,
      }),
    });
    if (res.ok) { const d = await res.json(); return { resultado: 'ok', venta_id: d.venta_id, url: d.url }; }
    if (res.status >= 400 && res.status < 500 && res.status !== 408 && res.status !== 429) {
      const d = await res.json().catch(() => ({}));
      return { resultado: 'rechazado', error: d.error || 'El pedido no pudo procesarse.' };
    }
    throw new Error('HTTP ' + res.status);
  }

  async function _enviarPendientes() {
    const r = { enviados: [], rechazados: [], errores: 0 };
    const cola = (await AppDB.listar()).filter((p) => p.estado === 'pendiente');
    for (const p of cola) {
      try {
        const o = await enviarUno(p);
        if (o.resultado === 'ok') {
          await AppDB.actualizar(p.id, { estado: 'sincronizado', venta_id: o.venta_id, url: o.url });
          r.enviados.push({ id: p.id, venta_id: o.venta_id, url: o.url });
        } else {
          await AppDB.actualizar(p.id, { estado: 'rechazado', error: o.error });
          r.rechazados.push({ id: p.id, error: o.error });
        }
      } catch (e) { r.errores++; }
    }
    return r;
  }

  // Web Locks: página y service worker nunca envían la cola al mismo tiempo.
  function enviarPendientes() {
    const locks = g.navigator && g.navigator.locks;
    return locks ? locks.request('dulces-sync', _enviarPendientes) : _enviarPendientes();
  }

  // Badging API: pedidos pendientes sobre el ícono de la app.
  async function actualizarBadge() {
    const n = (await AppDB.listar()).filter((p) => p.estado === 'pendiente').length;
    try {
      if (n > 0) await g.navigator.setAppBadge?.(n); else await g.navigator.clearAppBadge?.();
    } catch (e) { /* sin soporte: se ignora */ }
    return n;
  }

  g.AppDB = AppDB;
  g.AppPedidos = { enviarPendientes, actualizarBadge, obtenerCsrf };
})(self);
