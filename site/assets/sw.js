/* Portolea — service worker (D133). Il ne touche qu'aux fichiers statiques du site : feuilles, scripts et index liés avec
   leur version (?v=…), polices, marque et bibliothèques de carte ; tout le reste (pages, données, météo, API, photos,
   fonds de carte) va au réseau sans passer par lui. Une page demandée sans réseau reçoit /hors-ligne/. La version vient
   du build : un site republié change le fichier, donc le worker, qui efface alors l'ancien cache. Servi à la racine
   (portée /), sans minification. */
'use strict';
var VERSION = '__VERSION__';
var CACHE = 'portolea-' + VERSION;
var HORS_LIGNE = '/hors-ligne/';
var STATIQUE = /^\/assets\/(?:[^/?]+\.(?:css|js|json|svg)\?v=|polices\/|marque\/|vendor\/(?!tesseract\/)[^/]+\/[^/]+\.js$)/;  // tesseract (D099) : lourd, rare

self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(CACHE).then(function (c) { return c.add(HORS_LIGNE); }).then(function () { return self.skipWaiting(); }));
});

self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (cles) {
    return Promise.all(cles.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener('fetch', function (e) {
  var requete = e.request;
  if (requete.method !== 'GET') return;
  var url = new URL(requete.url);
  if (url.origin !== self.location.origin) return;
  if (requete.mode === 'navigate') {
    e.respondWith(fetch(requete).catch(function () { return caches.match(HORS_LIGNE); }));
    return;
  }
  if (!STATIQUE.test(url.pathname + url.search)) return;
  e.respondWith(caches.match(requete).then(function (gardee) {
    return gardee || fetch(requete).then(function (reponse) {
      if (reponse.ok && reponse.type === 'basic') {
        var copie = reponse.clone();
        caches.open(CACHE).then(function (c) { c.put(requete, copie); });
      }
      return reponse;
    });
  }));
});
