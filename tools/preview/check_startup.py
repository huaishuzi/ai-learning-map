"""Check injected, file:// and plain static launches with isolated Edge profiles."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / 'frontend'
PACKAGES = sorted((ROOT / 'exports').glob('*.lmap'))


class Static(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(browser, url, preview):
    page = browser.new_page()
    page.set_default_timeout(12000)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    if not preview:
        page.route('**/node_modules/**', lambda route: route.abort())
        for port in (5221, 5205, 5215):
            page.route(f'http://127.0.0.1:{port}/**', lambda route: route.abort())
    page.goto(url)
    if not preview:
        page.wait_for_selector('#pickBooks')
        page.set_input_files('#packages', dict(name='broken.lmap', mimeType='application/zip', buffer=b'bad'))
        page.wait_for_selector('#pickBooks')
        assert '无法添加' in page.inner_text('#startupStatus')
        page.set_input_files('#packages', PACKAGES)
    page.wait_for_selector('.library')
    assert page.locator('.volume').count() >= 1
    if preview:
        assert page.url.startswith('http://127.0.0.1:')
        assert page.evaluate('!studioLibrary.assets')
        page.goto(url+'?open=home')
        page.wait_for_selector('body[data-screen=home] #surface h1')
        page.locator('nav [data-a=shelf]').click()
    else:
        assert page.locator('.volume').count() == len(PACKAGES)
        page.reload()
        page.wait_for_function('Array.from(document.querySelectorAll(".volume img")).filter(i=>i.naturalWidth).length === '+str(len(PACKAGES)))
        assert page.evaluate('async () => (await ensurePages()).length === pageCount')
    page.locator('nav [data-a=home]').click()
    page.wait_for_selector('#surface h1')
    assert page.inner_text('#surface').strip()
    page.locator('[data-a=shelf]:visible').first.click()
    if not preview:
        for title in ('C Primer Plus', '微积分'):
            page.locator('.volume').filter(has_text=title).locator('.openBook').click()
            page.wait_for_selector('#paper canvas, #paper iframe')
            assert title in page.evaluate('activeBook.meta.book')
            assert page.evaluate('async () => (await ensurePages()).length === pageCount')
            page.locator('[data-a=shelf]:visible').first.click()
    assert not errors, errors
    print('PASS', url, 'preview' if preview else 'standalone', page.url)
    page.close()


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), partial(Static, directory=str(FRONTEND))) as http:
        Thread(target=http.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pl:
                browser = pl.chromium.launch(channel='msedge')
                for preview in (False, True):
                    for url in ((FRONTEND / 'index.html').as_uri(), f'http://127.0.0.1:{http.server_port}/index.html'):
                        check(browser, url, preview)
                browser.close()
        finally:
            http.shutdown()
