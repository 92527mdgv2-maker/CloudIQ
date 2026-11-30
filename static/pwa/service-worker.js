"use strict";
const CACHE = "cloudiq-offline-v1";
const OFFLINE = "/static/pwa/offline.html";
self.addEventListener("install", event => {
    event.waitUntil(caches.open(CACHE).then(cache => cache.add(OFFLINE)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", event => {
    event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith("cloudiq-offline-") && key !== CACHE).map(key => caches.delete(key)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", event => {
    if (event.request.method !== "GET" || event.request.mode !== "navigate" || new URL(event.request.url).origin !== self.location.origin) return;
    event.respondWith(fetch(event.request).catch(async () => {
        const cached = await caches.match(OFFLINE);
        return cached || new Response("CloudIQ needs an internet connection. Reconnect and reload.", {status: 503, headers: {"Content-Type": "text/plain"}});
    }));
});
