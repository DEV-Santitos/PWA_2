# Sistema de Gestión de Venta de Dulces

Django + Bootstrap 5 + SQLite + Docker. Dos roles: **Cliente** (catálogo/carrito,
sin login) y **Propietario** (login exclusivo, gestión total).

## 1. Correr en GitHub Codespaces

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py crear_propietario --username admin --password "TuClaveSegura123"
python manage.py runserver 0.0.0.0:8000
```

Abre el puerto 8000 (Codespaces lo detecta solo). El catálogo del cliente está
en `/`. El login del propietario está en `/propietario/login/` (esta URL no
aparece en ningún enlace visible para el cliente).

## 2. Correr con Docker (local o Codespaces)

```bash
cp .env.example .env      # edita SECRET_KEY y DEBUG=True para probar local
docker compose up --build
```

Luego, en otra terminal, crea el propietario dentro del contenedor:

```bash
docker compose exec web python manage.py crear_propietario --username admin --password "TuClaveSegura123"
```

## 3. Desplegar en Render.com

1. Sube este repo a GitHub.
2. En Render: **New > Web Service** → conecta el repo → Render detecta el
   `Dockerfile` automáticamente (o usa el `render.yaml` incluido con
   **Blueprint**).
3. Variables de entorno a configurar en Render (Settings > Environment):
   - `SECRET_KEY` (Render puede generarla sola con `generateValue: true`)
   - `DEBUG=False`
   - `ALLOWED_HOSTS=.onrender.com`
4. Una vez desplegado, abre la **Shell** de Render y corre una sola vez:
   ```bash
   python manage.py crear_propietario --username admin --password "TuClaveSegura123"
   ```

⚠️ **Nota sobre la base de datos en Render:** el plan gratuito de Render usa
un disco efímero — si el servicio se reinicia, el `db.sqlite3` se puede
borrar. Para uso real recomiendo exportar la BD seguido (módulo
"Exportar BD" del propietario) o, cuando quieras algo más robusto, migrar a
Postgres (Render ofrece uno gratis; solo cambiaría `DATABASES` en
`settings.py`, el resto del proyecto no se toca).

## Módulos incluidos

**Propietario** (`/propietario/...`, requiere login):
- `productos/` — alta/edición/baja de productos, conversión automática
  piezas ↔ Cajas/Bolsas/Estuches, estatus automático (Con existencia /
  Agotado) + manual (Descontinuado)
- `inventario/` — corte de caja por rango de fechas (ganancia vs
  reinversión, efectivo vs transferencia), sugerido de compra, registro de
  reposiciones de stock
- `ventas/` — listado de ventas, marcar transferencias como pagadas
- `dashboard/` — gráfica de pastel de piezas vendidas + resumen
- `core` → `/propietario/exportar-bd/` — descarga el `.sqlite3` completo

**Cliente** (rutas públicas, sin login):
- `/` — catálogo con foto, nombre, precio, existencia y estatus (círculo de
  color)
- `/carrito/` — agregar/quitar productos, checkout con nombre obligatorio y
  método de pago (Efectivo / Transferencia / Otro)

## Despliegue en Render

1. Sube **el contenido** de esta carpeta a un repositorio de GitHub (`Dockerfile` y `manage.py` en la raíz).
2. Render crea un *Web Service* (runtime Docker) desde ese repositorio y una base **Postgres** enlazada con `DATABASE_URL`. Sin esa variable la app usa SQLite local.
3. Variables de entorno: `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS=.onrender.com`, `DATABASE_URL`, `ADMIN_USERNAME` y `ADMIN_PASSWORD` (propietario inicial, se crea una sola vez al arrancar y **nunca** pisa una contraseña existente) y, para push, `VAPID_PUBLIC_KEY` / `VAPID_PRIVATE_KEY` / `VAPID_CONTACT` (`python manage.py generar_vapid`).
4. Plan gratis, qué esperar: el servicio se duerme tras 15 min sin visitas (la primera visita tarda); su disco es temporal (**las fotos subidas se pierden al reiniciar**; la base de datos no); no hay terminal; el Postgres gratis **expira a los 30 días y no tiene respaldos**. Para uso real: Postgres de pago y un disco persistente (o almacenamiento externo) para las fotos.

## PWA y funciones en segundo plano

La app es instalable (Edge/Chrome: ícono de instalar en la barra de direcciones)
y usa las APIs de [Microsoft Learn: sincronización en segundo plano](https://learn.microsoft.com/es-es/microsoft-edge/progressive-web-apps/how-to/background-syncs):

| API | Para qué se usa aquí | Código |
|---|---|---|
| Background Sync (`sync-pedidos`) | Confirmar el carrito sin conexión: el pedido se guarda en IndexedDB y se envía al reconectar | `static/pwa/pwa-core.js`, `core/templates/pwa/sw.js`, `ventas.views.sincronizar_pedido` |
| Periodic Background Sync (`actualizar-catalogo`) | Refrescar catálogo/fotos cada ~24 h y avisar si hay dulces nuevos | `revisarCatalogo()` en `sw.js` |
| Background Fetch (`catalogo-offline`) | Botón «Guardar catálogo sin conexión» en el catálogo | `PWA.descargarCatalogo()` |
| Badging + Notifications | Pedidos pendientes sobre el ícono; aviso al registrarse el pedido | `actualizarBadge()`, `notificar()` |

Detalles importantes:
- El service worker se sirve en `/sw.js` (alcance `/`). **No** intercepta ni cachea `/propietario/` ni `/admin/`.
- Los pedidos llevan un `client_uuid` (migración `ventas/0002`): si el envío se reintenta, **no se duplica la venta ni el descuento de stock**.
- Un pedido rechazado (p. ej. sin existencia, HTTP 422) no se reintenta; se avisa al cliente.
- Al cambiar archivos de `static/pwa/` sube `PWA_VERSION` (variable de entorno) para renovar la caché.
- Limitación: el carrito vive en la sesión del servidor, así que sin conexión solo se puede **confirmar** lo que ya estaba en el carrito, no agregar productos nuevos.
- Prueba en DevTools (F12 → Application): *Service workers* (botones Sync / Periodic Sync con las etiquetas de la tabla), *Background services* para registrar eventos, y Network → *Offline*.
- Las pruebas del backend: `python manage.py test`.

### Barra de título, tema y compartir
- `static/pwa/toolbar.js` / `toolbar.css`: barra con 🌓 tema, 📋 copiar, 📤 compartir, 🔄 sincronizar y 🔔 notificaciones. En escritorio instalada usa *Window Controls Overlay* (`display_override` en `core.views.manifest`).
- Cada página puede definir `window.contenidoCompartible()` para decidir qué se copia/comparte (catálogo y carrito ya lo hacen).
- El manifiesto declara `share_target` (GET): lo compartido desde otras apps filtra el catálogo.
- El tema usa `data-bs-theme` de Bootstrap 5.3 (se cambió `bg-white`/`bg-light` por `bg-body`/`bg-body-tertiary`).

### Notificaciones push (servidor → dispositivo)
1. `python manage.py generar_vapid` y guarda las 3 variables (`VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_CONTACT`) en el entorno. En PowerShell: `$env:VAPID_PUBLIC_KEY="..."` (igual para las otras) y luego `python manage.py runserver` **en la misma terminal**. En Render, agrégalas como Environment Variables.
2. `python manage.py migrate` (crea la tabla `PushSuscripcion`).
3. Abre el sitio y pulsa el botón 🔔 (abajo a la izquierda). Los clientes reciben **«Novedad en Dulces»** cuando el propietario crea un producto; el propietario (con sesión iniciada) recibe **«Nueva venta»** con el total.
4. Envío manual: `python manage.py enviar_push "Título" "Mensaje"` (`--staff` para el personal).
Sin claves VAPID el push queda apagado y la app funciona igual.

## Siguiente paso

Cuando me pases los layouts que mencionaste, ajusto las plantillas
(`templates/`, `productos/templates/`, etc.) para que calcen con tu diseño
exacto sin tocar la lógica de negocio.
