"""Render the local HTML share-card source; uses the browser-test dependencies."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import argparse
import os
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cases', action='store_true', help='Render the three demo covers')
    covers = {
        'svodka': ('Сводка', 'Сравнение цен поставщиков · Расчёт в браузере'),
        'commit-to-learn': ('Commit to Learn', 'Кто может создать курс? · Express и Prisma'),
        'testops-copilot': ('TestOps Copilot', 'Статусы генерации теста · FastAPI и Celery'),
    } if parser.parse_args().cases else {'profile': None}
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as playwright:
            options = {'headless': True}
            if os.environ.get('PORTFOLIO_CHROMIUM'):
                options['executable_path'] = os.environ['PORTFOLIO_CHROMIUM']
            browser = playwright.chromium.launch(**options)
            try:
                page = browser.new_page(viewport={'width': 1200, 'height': 630}, device_scale_factor=1)
                page.goto(f'http://127.0.0.1:{server.server_port}/scripts/social-cover.html', wait_until='networkidle')
                for slug, content in covers.items():
                    if content:
                        title, subtitle = content
                        page.locator('header').evaluate("(el) => el.textContent = 'ПЁТР КАБАНОВ  /  ДЕМО'")
                        page.locator('h1').evaluate('''(el, title) => {
                            const split = title.lastIndexOf(' ');
                            const dot = el.querySelector('span');
                            if (split < 0) { el.replaceChildren(title, dot); return; }
                            el.replaceChildren(title.substring(0, split), document.createElement('br'),
                                               title.slice(split + 1), dot);
                        }''', title)
                        page.locator('footer').evaluate('(el, text) => el.textContent = text', subtitle)
                    page.evaluate('document.fonts.ready')
                    if page.evaluate('document.documentElement.scrollWidth > 1200 || document.documentElement.scrollHeight > 630'):
                        raise ValueError(f'{slug} exceeds the 1200 × 630 canvas')
                    page.screenshot(path=str(ROOT / f'docs/assets/social-{slug}.png'))
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    print('Rendered 1200 × 630 covers:', ', '.join(covers))


if __name__ == '__main__':
    main()
