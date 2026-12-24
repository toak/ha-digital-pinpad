/* Network only. Never cache credentials, status, commands or the guest page. */
self.addEventListener("fetch", event => {
  if (event.request.mode !== "navigate") return;
  event.respondWith(fetch(event.request).catch(() => new Response(
    self.navigator.language?.startsWith("de") ? "Keine Verbindung. Bitte WLAN prüfen und neu laden." : "Offline. Check Wi-Fi and reload.",
    {status:503,headers:{"Content-Type":"text/plain; charset=utf-8","Cache-Control":"no-store"}}
  )));
});
