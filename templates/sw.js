// Only handle page navigations. Keep account data and photos out of offline storage.
self.addEventListener("fetch", event => {
    const request = event.request;
    if (request.mode !== "navigate" || request.method !== "GET") return;
    if (new URL(request.url).origin !== self.location.origin) return;
    event.respondWith(fetch(request).catch(() => new Response(`
        <!doctype html><html lang="en"><head>
        <meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Connection unavailable · HOMIE</title>
        <style>
          body { margin: 12vh auto; max-width: 28rem; padding: 1.5rem; color: #172d42; font: 1rem/1.5 system-ui; }
          strong { color: #ae3947; }
          button { background: #096975; color: white; border: 0; border-radius: 2rem; padding: .8rem 1.6rem; font: inherit; }
        </style></head><body><main>
        <strong>HOMIE</strong><h1>We couldn’t connect</h1>
        <p>Check your internet connection and try again to see the latest rooms and profiles.</p>
        <button onclick="location.reload()">Try again</button>
        </main></body></html>`, {
        status: 503,
        headers: {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"}
    })));
});
