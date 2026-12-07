// Barra de herramientas: tema, copiar, compartir, sincronizar, notificaciones.
// En modo Window Controls Overlay se dibuja en el área de la barra de título.
//
//   Toolbar.init({ titulo, icono, contenido, sincronizar?, notificaciones? })
//   Toolbar.setPendientes(n) · Toolbar.setNotif('activo'|'inactivo'|'no-disponible', textoAyuda) · Toolbar.toast(msg)
(function (g) {
  const d = document;
  const root = d.documentElement;
  const SVG = (p) => `<svg viewBox="0 0 24 24" aria-hidden="true">${p}</svg>`;
  const ICONOS = {
    luna: SVG('<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>'),
    sol: SVG('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'),
    copiar: SVG('<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/>'),
    compartir: SVG('<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="M8.6 10.5l6.8-4M8.6 13.5l6.8 4"/>'),
    sync: SVG('<path d="M21 12a9 9 0 0 1-15.5 6.2L3 16"/><path d="M3 12A9 9 0 0 1 18.5 5.8L21 8"/><path d="M21 3v5h-5"/><path d="M3 21v-5h5"/>'),
    campana: SVG('<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/>'),
    campanaOff: SVG('<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.7 21a2 2 0 0 1-3.4 0"/><path d="M3 3l18 18"/>'),
  };

  let cfg = {};
  let barra = null;
  const btn = {};
  let colorMarca = null;
  let toastEl = null;
  let toastTimer = null;

  const debounce = (fn, ms) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };

  /* ---------- Toast ---------- */

  function toast(msg) {
    if (!toastEl) {
      toastEl = d.createElement('div');
      toastEl.id = 'tb-toast';
      toastEl.setAttribute('role', 'status');
      toastEl.setAttribute('aria-live', 'polite');
      d.body.append(toastEl);
    }
    toastEl.textContent = msg;
    toastEl.classList.add('tb-visible');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove('tb-visible'), 2600);
  }

  /* ---------- Tema claro / oscuro ---------- */

  function temaActual() { return root.dataset.tema === 'dark' ? 'dark' : 'light'; }

  function aplicarTema(t, guardar) {
    root.dataset.tema = t;
    root.setAttribute('data-bs-theme', t);          // Bootstrap 5.3 (Dulces)
    if (guardar) { try { localStorage.setItem('tema', t); } catch (e) { /* sin almacenamiento */ } }
    pintarBotonTema();
    actualizarThemeColor();
  }

  function pintarBotonTema() {
    if (!btn.tema) return;
    const oscuro = temaActual() === 'dark';
    btn.tema.innerHTML = oscuro ? ICONOS.sol : ICONOS.luna;
    const txt = oscuro ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro';
    btn.tema.title = txt;
    btn.tema.setAttribute('aria-label', txt);
  }

  // El color de la barra de título del sistema sigue al tema (y a la barra en modo WCO).
  function actualizarThemeColor() {
    let meta = d.querySelector('meta[name="theme-color"]');
    if (!meta) { meta = d.createElement('meta'); meta.name = 'theme-color'; d.head.append(meta); }
    if (colorMarca === null) colorMarca = meta.content || '#ffffff';
    const wco = g.navigator.windowControlsOverlay && g.navigator.windowControlsOverlay.visible;
    meta.content = wco && barra ? getComputedStyle(barra).backgroundColor
      : (temaActual() === 'dark' ? '#1c2024' : colorMarca);
  }

  /* ---------- Copiar y compartir ---------- */

  async function contenido() {
    const c = (await cfg.contenido()) || {};
    return { title: c.title || d.title, text: c.text || '', url: c.url || '' };
  }

  const textoPlano = (c) => [c.text || c.title, c.url].filter(Boolean).join('\n');

  async function copiarTexto(texto) {
    try {
      await g.navigator.clipboard.writeText(texto);
    } catch (e) {                                   // respaldo para contextos sin Clipboard API
      const ta = d.createElement('textarea');
      ta.value = texto; ta.style.cssText = 'position:fixed;opacity:0';
      d.body.append(ta); ta.select();
      const ok = d.execCommand('copy');
      ta.remove();
      if (!ok) throw e;
    }
  }

  async function copiar() {
    try {
      await copiarTexto(textoPlano(await contenido()));
      toast('Copiado al portapapeles ✅');
    } catch (e) {
      toast('No se pudo copiar');
    }
  }

  async function compartir() {
    const c = await contenido();
    const datos = { title: c.title, text: c.text };
    if (c.url) datos.url = c.url;
    const nav = g.navigator;
    if (!nav.share || (nav.canShare && !nav.canShare(datos))) {
      try { await copiarTexto(textoPlano(c)); toast('Aquí no se puede compartir: se copió al portapapeles'); }
      catch (e) { toast('No se pudo compartir'); }
      return;
    }
    try {
      await nav.share(datos);
    } catch (e) {
      if (e && e.name !== 'AbortError') toast('No se pudo compartir');   // cancelar el diálogo no es un error
    }
  }

  /* ---------- Sincronizar y notificaciones ---------- */

  async function sincronizar() {
    btn.sync.classList.add('tb-girando');
    try {
      await cfg.sincronizar();
      toast(g.navigator.onLine ? 'Sincronización solicitada 🔄' : 'Sin conexión: se enviará al reconectar');
    } catch (e) {
      toast('No se pudo sincronizar');
    } finally {
      setTimeout(() => btn.sync.classList.remove('tb-girando'), 700);
    }
  }

  function setPendientes(n) {
    if (!btn.sync) return;
    let b = btn.sync.querySelector('.tb-badge');
    if (!n) { if (b) b.remove(); return; }
    if (!b) { b = d.createElement('span'); b.className = 'tb-badge'; btn.sync.append(b); }
    b.textContent = n > 9 ? '9+' : String(n);
    btn.sync.title = `Sincronizar (${n} pendiente${n > 1 ? 's' : ''})`;
  }

  function setNotif(estado, ayuda) {
    const b = btn.notif;
    if (!b) return;
    b.innerHTML = estado === 'activo' ? ICONOS.campana : ICONOS.campanaOff;
    b.classList.toggle('tb-activo', estado === 'activo');
    b.disabled = estado === 'no-disponible';
    const txt = ayuda || { activo: 'Notificaciones activas', inactivo: 'Activar notificaciones push', 'no-disponible': 'Notificaciones no disponibles' }[estado];
    b.title = txt;
    b.setAttribute('aria-label', txt);
  }

  /* ---------- Window Controls Overlay ---------- */

  function alCambiarGeometria() {
    const wco = g.navigator.windowControlsOverlay;
    root.classList.toggle('tb-wco', !!(wco && wco.visible));
    actualizarThemeColor();
  }

  /* ---------- Montaje ---------- */

  function boton(id, icono, titulo, alClic) {
    const b = d.createElement('button');
    b.type = 'button';
    b.dataset.accion = id;
    b.innerHTML = icono;
    b.title = titulo;
    b.setAttribute('aria-label', titulo);
    b.addEventListener('click', alClic);
    btn[id] = b;
    return b;
  }

  function init(config) {
    cfg = config;
    barra = d.createElement('header');
    barra.id = 'app-titlebar';
    barra.setAttribute('role', 'toolbar');
    barra.setAttribute('aria-label', 'Herramientas de ' + (cfg.titulo || 'la aplicación'));

    if (cfg.icono) {
      const img = d.createElement('img');
      img.className = 'tb-icon'; img.src = cfg.icono; img.alt = '';
      barra.append(img);
    }
    const t = d.createElement('span');
    t.className = 'tb-title'; t.textContent = cfg.titulo || d.title;
    const sp = d.createElement('span');
    sp.className = 'tb-spacer';
    barra.append(t, sp);

    barra.append(boton('tema', ICONOS.luna, 'Cambiar tema', () => aplicarTema(temaActual() === 'dark' ? 'light' : 'dark', true)));
    barra.append(boton('copiar', ICONOS.copiar, 'Copiar', copiar));
    barra.append(boton('compartir', ICONOS.compartir, 'Compartir', compartir));
    if (cfg.sincronizar) barra.append(boton('sync', ICONOS.sync, 'Sincronizar', sincronizar));
    if (cfg.notificaciones) {
      barra.append(boton('notif', ICONOS.campanaOff, 'Notificaciones', () => cfg.notificaciones()));
      setNotif('no-disponible', 'Comprobando notificaciones…');
    }
    d.body.prepend(barra);

    colorMarca = (d.querySelector('meta[name="theme-color"]') || {}).content || null;
    pintarBotonTema();

    // Sin preferencia guardada, el tema sigue al del sistema.
    const mq = g.matchMedia('(prefers-color-scheme: dark)');
    mq.addEventListener('change', (e) => {
      let guardado = null;
      try { guardado = localStorage.getItem('tema'); } catch (_) { /* nada */ }
      if (!guardado) aplicarTema(e.matches ? 'dark' : 'light', false);
    });

    // Reaccionar a los cambios de la superposición (se limita la frecuencia: se dispara al redimensionar).
    if ('windowControlsOverlay' in g.navigator) {
      g.navigator.windowControlsOverlay.addEventListener('geometrychange', debounce(alCambiarGeometria, 150));
    }
    alCambiarGeometria();
  }

  g.Toolbar = { init, setPendientes, setNotif, toast };
})(window);
