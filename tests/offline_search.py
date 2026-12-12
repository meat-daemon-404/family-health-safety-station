"""Run with Python Playwright and Chromium: python tests/offline_search.py."""
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
FILES = {"index.html", "pages/jijiu.html", "sw.js", "js/common.js",
         "js/app-home.js", "js/app-jijiu.js", "js/search.js"}


class Site(BaseHTTPRequestHandler):
    """Use the actual home/search flow with synthetic data and no cloud SDK."""

    def do_GET(self):
        path = urlsplit(self.path).path.removeprefix("/app/") or "index.html"
        if path in FILES:
            data = (ROOT / path).read_bytes()
        elif path == "js/data-firstaid.js":
            data = 'window.FIRSTAID_DATA = [{title:"测试甲"},{title:"测试乙"}];'.encode()
        else:
            data = b""
        self.send_response(200)
        self.send_header("Content-Type", ("text/javascript" if path.endswith(".js")
                                          else "text/html") + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def check():
    with ThreadingHTTPServer(("127.0.0.1", 0), Site) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_BIN"))
        ctx = browser.new_context()
        ctx.route("https://**", lambda r: r.abort())
        page = ctx.new_page()
        page.set_default_timeout(8000)
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            page.goto(origin + "/setup")
            page.evaluate("""async () => {
                const sibling = await caches.open('another-app');
                await sibling.put('/app/pages/jijiu.html', new Response('wrong app'));
                const old = await caches.open('hfs-v3-cache');
                await old.put('/app/index.html', new Response('old shell'));
            }""")
            page.goto(origin + "/app/")
            page.evaluate("navigator.serviceWorker.ready")
            page.wait_for_function("!!navigator.serviceWorker.controller")
            keys = page.evaluate("caches.keys()")
            ctx.set_offline(True)
            page.locator('#global-search input').fill('测试甲')
            page.locator('#global-search button').click()
            page.wait_for_url('**/pages/jijiu.html?q=*')
            print("cache names:", keys, "offline page:", page.title())
            assert page.locator('body').get_attribute('data-page') == 'jijiu'
            assert page.locator('#fa-search').input_value() == '测试甲'
            assert page.locator('.fa-card h3').all_text_contents() == ['测试甲']
            page.locator('#fa-search').fill('')
            assert page.locator('.fa-card').count() == 2
            assert 'another-app' in keys and 'hfs-v3-cache' not in keys
            assert await_sibling(page) == 'wrong app'
            print('PASS: offline query, clear, cache isolation, and upgrade')
        finally:
            browser.close()
            server.shutdown()


def await_sibling(page):
    return page.evaluate("""async () => {
        const sibling = await caches.open('another-app');
        return (await sibling.match('/app/pages/jijiu.html')).text();
    }""")


if __name__ == "__main__":
    check()
