// static/sw.js
const CACHE_NAME = 'atempo-cache-v1';

// Archivos vitales que se guardarán en el móvil para uso sin conexión
const urlsToCache = [
  '/',
  '/dashboard',
  '/utilidades',
  '/static/css/base.css',
  '/static/css/utilidades.css',
  '/static/js/afinador.js',
  '/static/js/metronomo.js',
  '/static/manifest.json',
  '/static/img/icon-192.png',
  '/static/img/icon-512.png'
];

// 1. INSTALACIÓN: Guarda los archivos en caché
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => {
        console.log('Archivos en caché listos para modo offline');
        return cache.addAll(urlsToCache);
      })
  );
});

// 2. INTERCEPTOR DE RED (Estrategia: Network First, fallback to Cache)
self.addEventListener('fetch', event => {
  // Solo interceptamos peticiones GET (no interceptamos el login/formularios POST)
  if (event.request.method !== 'GET') return;

  event.respondWith(
    fetch(event.request)
      .then(response => {
        // Si hay internet, clonamos la respuesta fresca en caché y la devolvemos
        const responseClone = response.clone();
        caches.open(CACHE_NAME).then(cache => {
          cache.put(event.request, responseClone);
        });
        return response;
      })
      .catch(() => {
        // SI NO HAY INTERNET: Buscamos en la caché del móvil
        return caches.match(event.request);
      })
  );
});

// 3. LIMPIEZA: Borra cachés antiguas si actualizas la versión (v2, v3...)
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(cacheNames => {
      return Promise.all(
        cacheNames.map(cacheName => {
          if (cacheName !== CACHE_NAME) {
            return caches.delete(cacheName);
          }
        })
      );
    })
  );
});