/* Service Worker PWA · Turismo San Antonio 2026-2027
 * Estrategia pragmatica con rutas 100% relativas a self.registration.scope:
 * - App Shell y datos: Network-first con fallback a cache (actualizacion instantanea con red)
 * - CDN (Leaflet / Google Fonts): Stale-while-revalidate
 * - Audios (.mp3): Cache-first bajo demanda (soporte Range 206 para reproduccion offline)
 * - Tiles de mapa: Cache oportunista FIFO con tope MAX_TILES
 * - editor_rutas.html: excluido (siempre directo a red)
 */

const VERSION_SW = "v1";
const CACHE_SHELL = `turismo-sa-shell-${VERSION_SW}`;
const CACHE_AUDIOS = `turismo-sa-audios-${VERSION_SW}`;
const CACHE_TILES = `turismo-sa-tiles-${VERSION_SW}`;
const CACHES_VIGENTES = new Set([CACHE_SHELL, CACHE_AUDIOS, CACHE_TILES]);
const MAX_TILES = 120;

const NUCLEO_PRECACHE = [
  "./",
  "./index.html",
  "./rutas.html",
  "./rutas_datos.js",
  "./i18n/idiomas.json",
  "./manifest.webmanifest",
  "./icons/icon-192.png"
];

const CDN_HOSTS = new Set([
  "unpkg.com",
  "fonts.googleapis.com",
  "fonts.gstatic.com"
]);

const TILE_HOSTS = new Set([
  "tile.openstreetmap.org",
  "a.tile.openstreetmap.org",
  "b.tile.openstreetmap.org",
  "c.tile.openstreetmap.org",
  "server.arcgisonline.com"
]);

function resolverScope(rel) {
  return new URL(rel, self.registration.scope).href;
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_SHELL).then(async (cache) => {
      for (const rel of NUCLEO_PRECACHE) {
        try {
          const url = resolverScope(rel);
          const resp = await fetch(new Request(url, { cache: "reload" }));
          if (resp && resp.ok) {
            await cache.put(url, resp);
          }
        } catch {
          // Si algun recurso falla en instalacion, no bloquear el SW completo
        }
      }
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((nombres) =>
      Promise.all(
        nombres
          .filter((n) => !CACHES_VIGENTES.has(n))
          .map((n) => caches.delete(n))
      )
    ).then(() => self.clients.claim())
  );
});

async function limitarCacheFIFO(cacheName, maxItems) {
  const cache = await caches.open(cacheName);
  const keys = await cache.keys();
  const exceso = keys.length - maxItems;
  for (let i = 0; i < exceso; i += 1) {
    await cache.delete(keys[i]);
  }
}

async function responderRangoAudio(respCompleta, rangeHeader) {
  const buf = await respCompleta.arrayBuffer();
  const total = buf.byteLength;
  const match = /bytes=(\d*)-(\d*)/.exec(rangeHeader || "");
  if (!match) return new Response(buf, { status: 200, headers: { "Content-Type": "audio/mpeg", "Accept-Ranges": "bytes", "Content-Length": String(total) } });

  const start = match[1] ? parseInt(match[1], 10) : 0;
  const end = match[2] ? Math.min(parseInt(match[2], 10), total - 1) : total - 1;
  if (Number.isNaN(start) || Number.isNaN(end) || start > end || start >= total) {
    return new Response(null, { status: 416, headers: { "Content-Range": `bytes */${total}` } });
  }
  const chunk = buf.slice(start, end + 1);
  return new Response(chunk, {
    status: 206,
    statusText: "Partial Content",
    headers: {
      "Content-Type": respCompleta.headers.get("Content-Type") || "audio/mpeg",
      "Content-Range": `bytes ${start}-${end}/${total}`,
      "Accept-Ranges": "bytes",
      "Content-Length": String(chunk.byteLength)
    }
  });
}

async function manejarAudioCacheFirst(request, url) {
  const cache = await caches.open(CACHE_AUDIOS);
  const claveCanonica = url.origin + url.pathname;
  const rangeHeader = request.headers.get("range");
  const enCache = await cache.match(claveCanonica);

  if (enCache) {
    return rangeHeader ? responderRangoAudio(enCache.clone(), rangeHeader) : enCache;
  }

  try {
    const resp = await fetch(new Request(claveCanonica, { credentials: "same-origin" }));
    if (resp && resp.ok && resp.status === 200) {
      await cache.put(claveCanonica, resp.clone());
      return rangeHeader ? responderRangoAudio(resp.clone(), rangeHeader) : resp;
    }
    return resp;
  } catch {
    return new Response("", { status: 503, statusText: "Audio no disponible sin conexion" });
  }
}

async function manejarTileFIFO(request) {
  const cache = await caches.open(CACHE_TILES);
  const enCache = await cache.match(request);
  if (enCache) return enCache;

  try {
    const resp = await fetch(request);
    if (resp && (resp.ok || resp.type === "opaque")) {
      await cache.put(request, resp.clone());
      limitarCacheFIFO(CACHE_TILES, MAX_TILES).catch(() => {});
    }
    return resp;
  } catch {
    return new Response("", { status: 503, statusText: "Mapa sin conexion" });
  }
}

async function manejarCdnSWR(request) {
  const cache = await caches.open(CACHE_SHELL);
  const enCache = await cache.match(request);
  const promRed = fetch(request).then(async (resp) => {
    if (resp && (resp.ok || resp.type === "opaque")) {
      await cache.put(request, resp.clone());
    }
    return resp;
  }).catch(() => null);

  if (enCache) return enCache;
  const respRed = await promRed;
  return respRed || new Response("", { status: 503, statusText: "Recurso CDN sin conexion" });
}

async function manejarShellNetworkFirst(request, url) {
  const cache = await caches.open(CACHE_SHELL);
  const esHtml = request.mode === "navigate" || url.pathname.endsWith(".html") || url.pathname.endsWith("/");
  const claveCanonica = esHtml ? (url.origin + url.pathname) : url.href;

  try {
    const resp = await fetch(request);
    if (resp && resp.ok) {
      await cache.put(claveCanonica, resp.clone());
    }
    return resp;
  } catch {
    const directo = await cache.match(claveCanonica);
    if (directo) return directo;
    const sinQuery = await cache.match(url.origin + url.pathname, { ignoreSearch: true });
    if (sinQuery) return sinQuery;
    if (esHtml) {
      if (url.pathname.endsWith("/rutas.html")) {
        const fallbackRutas = await cache.match(resolverScope("./rutas.html"));
        if (fallbackRutas) return fallbackRutas;
      }
      const fallbackIndex = await cache.match(resolverScope("./index.html"));
      if (fallbackIndex) return fallbackIndex;
    }
    return new Response("", { status: 503, statusText: "Sin conexion" });
  }
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  let url;
  try {
    url = new URL(request.url);
  } catch {
    return;
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") return;

  // Excluir siempre editor_rutas.html (herramienta interna, directo a red)
  if (url.origin === self.location.origin && url.pathname.endsWith("/editor_rutas.html")) {
    return;
  }

  // Tiles de mapa con tope FIFO
  if (TILE_HOSTS.has(url.hostname)) {
    event.respondWith(manejarTileFIFO(request));
    return;
  }

  // Librerias CDN (Leaflet y Google Fonts): Stale-while-revalidate
  if (CDN_HOSTS.has(url.hostname)) {
    event.respondWith(manejarCdnSWR(request));
    return;
  }

  // Solo interceptar mismo origen dentro del scope del SW
  if (url.origin !== self.location.origin) return;
  if (!url.href.startsWith(self.registration.scope)) return;

  // Audios .mp3: Cache-first bajo demanda (soporte Range)
  if (url.pathname.toLowerCase().endsWith(".mp3")) {
    event.respondWith(manejarAudioCacheFirst(request, url));
    return;
  }

  // App Shell, datos e i18n: Network-first con fallback a cache
  event.respondWith(manejarShellNetworkFirst(request, url));
});
