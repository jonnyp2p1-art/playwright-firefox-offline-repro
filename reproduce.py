from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import Error, TimeoutError, sync_playwright

HTML = b"""<!doctype html><title>Offline test</title>
<p id="result">synthetic fixture</p>
<script>navigator.serviceWorker.register('/sw.js').catch(()=>{});</script>"""
SW = b"""self.addEventListener("install", e => {
  e.waitUntil(caches.open("shell").then(c => c.addAll(["/"])).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.method === "GET" && e.request.mode === "navigate")
    e.respondWith(caches.match("/").then(r => r || fetch(e.request)));
});"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/sw.js"):
            self.send_error(404)
            return
        body, mime = (HTML, "text/html") if self.path == "/" else (SW, "text/javascript")
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run(browser, routed):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    context = browser.new_context()
    seen = []

    def guard(route):
        if route.request.url.startswith(origin + "/"):
            seen.append(route.request.resource_type)
            route.continue_()
        else:
            route.abort()

    try:
        if routed:
            context.route("**/*", guard)
        page = context.new_page()
        page.set_default_timeout(5000)
        page.goto(origin + "/")
        page.wait_for_function("()=>navigator.serviceWorker.controller?.state==='activated'")
        assert not routed or "document" in seen
        context.set_offline(True)
        page.wait_for_function("()=>!navigator.onLine")
        assert page.evaluate("()=>navigator.serviceWorker.controller?.state==='activated'")
        assert page.evaluate("async()=>!!(await caches.match('/'))")
        try:
            result = page.reload()
            print("routed:", routed, "status:", result.status, "worker:", result.from_service_worker)
        except TimeoutError:
            raise
        except Error as error:
            print("routed:", routed, str(error).splitlines()[0])
    finally:
        context.close()
        server.shutdown()
        thread.join()
        server.server_close()


with sync_playwright() as pw:
    with pw.firefox.launch(firefox_user_prefs={"browser.cache.disk.enable": False,
                                               "browser.cache.memory.enable": False}) as browser:
        print("Firefox", browser.version)
        run(browser, False)
        run(browser, True)
