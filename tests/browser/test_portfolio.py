"""Real-browser checks; run separately from the dependency-free static checks."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import os
import json
import unittest

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
PAGES = tuple(path.relative_to(ROOT / 'docs').as_posix() for path in sorted((ROOT / 'docs').rglob('*.html')))


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class PortfolioBrowserChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Serve below /docs/ to exercise relative URLs under a Pages project path.
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}/docs/'
        cls.playwright = sync_playwright().start()
        options = {'headless': True}
        engine = os.environ.get('PORTFOLIO_BROWSER', 'chromium')
        if engine == 'chromium' and os.environ.get('PORTFOLIO_CHROMIUM'):
            options['executable_path'] = os.environ['PORTFOLIO_CHROMIUM']
        cls.browser = getattr(cls.playwright, engine).launch(**options)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        self.context = self.browser.new_context(viewport={'width': 1440, 'height': 1000}, reduced_motion='reduce')
        self.page = self.context.new_page()
        self.errors = []
        self.page.on('pageerror', lambda error: self.errors.append(str(error)))

    def tearDown(self):
        artifact_folder = os.environ.get('PORTFOLIO_ARTIFACTS')
        result = self._outcome.result
        if artifact_folder and any(test is self for test, _ in result.errors + result.failures):
            folder = Path(artifact_folder)
            folder.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(folder / (self._testMethodName + '.png')), full_page=True)
        self.context.close()
        self.assertEqual(self.errors, [], 'Unexpected browser errors')

    def visit(self, path=''):
        self.page.goto(self.base + path, wait_until='networkidle')

    def assert_no_overflow(self):
        self.assertFalse(self.page.evaluate('document.documentElement.scrollWidth > innerWidth'))

    def assert_accessible(self):
        self.page.add_script_tag(path=str(ROOT / 'tests/browser/node_modules/axe-core/axe.min.js'))
        violations = self.page.evaluate('''async () => {
            const result = await axe.run(document, {
                runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa', 'best-practice']}
            });
            return result.violations.map(v => ({id: v.id, impact: v.impact,
                nodes: v.nodes.map(n => ({target: n.target, reason: n.failureSummary}))}));
        }''')
        self.assertEqual(violations, [], json.dumps(violations, ensure_ascii=False, indent=2))

    def test_lab_opens_procurement_demo(self):
        for width in (360, 1280):
            self.page.set_viewport_size({'width': width, 'height': 850})
            self.page.goto(self.base + 'products.html')
            link = self.page.locator('nav[aria-label="Продукты"] a[href="./svodka.html"]')
            self.assertEqual(link.count(), 1)
            link.focus()
            self.page.keyboard.press('Enter')
            expect(self.page.locator('output')).to_contain_text('1 750')
            self.page.locator('input').first.fill('2')
            expect(self.page.locator('output')).to_contain_text('750')
            self.assertTrue(self.page.evaluate('document.documentElement.scrollWidth <= innerWidth'))

    def test_accessibility_in_both_themes_and_dynamic_states(self):
        for width in (390, 1440):
            for path in PAGES:
                for theme in ('dark', 'light'):
                    with self.subTest(width=width, path=path, theme=theme):
                        self.page.set_viewport_size({'width': width, 'height': 900})
                        self.visit(path)
                        if self.page.locator('html').get_attribute('data-theme') != theme:
                            self.page.locator('.theme-toggle').click()
                        if path == 'index.html':
                            self.page.locator('[data-open-brief]').click()
                            self.page.locator('#studmeet-project details').evaluate('el => el.open = true')
                            self.page.locator('#predlozhka-project details').evaluate('el => el.open = true')
                        self.assert_accessible()
                        if path == 'index.html' and width == 390:
                            self.page.locator('.project-media').first.click()
                            self.assert_accessible()

    def test_brief_task_field_is_visible_on_short_screen(self):
        self.page.set_viewport_size({'width': 390, 'height': 320})
        for preference in ('reduce', 'no-preference'):
            with self.subTest(motion=preference):
                self.page.emulate_media(reduced_motion=preference)
                self.visit()
                self.page.locator('[data-open-brief]').click()
                expect(self.page.locator('#brief-goal')).to_be_focused()
                self.assertTrue(self.page.locator('#brief-goal').evaluate('el => {const r=el.getBoundingClientRect(); return r.top >= 74 && r.bottom <= innerHeight;}'))

    def test_mobile_menu_scrolls_in_landscape(self):
        self.page.set_viewport_size({'width': 390, 'height': 240})
        self.visit()
        self.page.locator('.menu-toggle').click()
        self.page.locator('#mobile-nav a').last.scroll_into_view_if_needed()
        self.assertTrue(self.page.locator('#mobile-nav a').last.evaluate('el => el.getBoundingClientRect().bottom <= innerHeight'))
        self.page.locator('#mobile-nav a').last.click()
        expect(self.page.locator('#contact')).to_be_focused()

    def test_modified_menu_link_does_not_hide_current_navigation(self):
        self.page.set_viewport_size({'width': 390, 'height': 844})
        self.visit()
        self.page.locator('.menu-toggle').click()
        self.page.locator('#mobile-nav a').first.click(modifiers=['ControlOrMeta'])
        expect(self.page.locator('#mobile-nav')).to_be_visible()
        expect(self.page.locator('.menu-toggle')).to_have_attribute('aria-expanded', 'true')

    def test_saved_motion_is_applied_without_main_script(self):
        self.page.emulate_media(reduced_motion='no-preference')
        self.page.add_init_script('localStorage.setItem("portfolio-reduced-motion", "true")')
        self.page.route('**/assets/main.js', lambda route: route.abort())
        self.visit()
        self.assertEqual(self.page.locator('.hero-title').evaluate('el => getComputedStyle(el).animationName'), 'none')

    def test_motion_preference_syncs_across_tabs_and_restored_pages(self):
        self.page.emulate_media(reduced_motion='no-preference')
        self.visit()
        other = self.context.new_page()
        other.emulate_media(reduced_motion='no-preference')
        other.goto(self.base + 'projects/testops-copilot.html')
        other.locator('.motion-toggle').click()
        expect(self.page.locator('.motion-toggle')).to_have_attribute('aria-pressed', 'true')
        other.locator('.motion-toggle').click()
        expect(self.page.locator('.motion-toggle')).to_have_attribute('aria-pressed', 'false')
        self.page.evaluate('localStorage.setItem("portfolio-reduced-motion", "true"); window.dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true}))')
        expect(self.page.locator('.motion-toggle')).to_have_attribute('aria-pressed', 'true')

    def test_restored_fields_refresh_the_message(self):
        self.visit('#project-brief')
        self.page.evaluate('document.getElementById("brief-goal").value="Восстановленная задача"; window.dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true}))')
        self.assertIn('Восстановленная задача', self.page.locator('#brief-message').input_value())

    def test_clipboard_writes_are_serialized_and_keep_keyboard_focus(self):
        self.page.add_init_script('''
            window.copyWrites = [];
            Object.defineProperty(navigator, 'clipboard', {value: {
                writeText: text => new Promise(resolve => window.copyWrites.push({text, finish: () => {
                    window.clipboardContent = text; resolve();
                }}))
            }});
        ''')
        self.visit('#project-brief')
        self.page.locator('#brief-goal').fill('Первый текст')
        self.page.locator('.brief-copy').focus()
        self.page.keyboard.press('Enter')
        expect(self.page.locator('.brief-copy')).to_be_focused()
        expect(self.page.locator('.brief-copy')).to_be_disabled()
        expect(self.page.locator('.brief-copy')).to_have_attribute('aria-busy', 'true')
        self.page.locator('#brief-goal').fill('Второй текст')
        # A second click/keypress must not start another uncancellable OS write.
        self.page.locator('.brief-copy').dispatch_event('click')
        self.page.locator('[data-copy="@rove63"]').dispatch_event('click')
        self.assertEqual(self.page.evaluate('window.copyWrites.length'), 1)
        self.page.evaluate('window.copyWrites[0].finish()')
        expect(self.page.locator('#brief-feedback')).to_contain_text('Сообщение изменилось')
        expect(self.page.locator('.brief-copy')).to_be_enabled()
        self.page.locator('.brief-copy').click()
        self.page.evaluate('window.copyWrites[1].finish()')
        expect(self.page.locator('#brief-feedback')).to_contain_text('Сообщение скопировано')
        self.assertEqual(self.page.evaluate('window.clipboardContent'), self.page.locator('#brief-message').input_value())

    def test_tablet_navigation_keeps_identity_and_focus(self):
        for path in ('', 'projects/studhubmeet.html'):
            with self.subTest(path=path):
                self.page.set_viewport_size({'width': 820, 'height': 844})
                self.visit(path)
                expect(self.page.locator('.brand .wordmark')).to_be_visible()
                expect(self.page.locator('.brand .monogram')).to_be_visible()
                expect(self.page.locator('.desktop-nav')).to_be_hidden()
                self.page.locator('.menu-toggle').click()
                expect(self.page.locator('#mobile-nav')).to_be_visible()
                self.assert_no_overflow()
                self.page.locator('#mobile-nav a').first.focus()
                self.page.keyboard.press('Escape')
                expect(self.page.locator('.menu-toggle')).to_be_focused()
                self.page.set_viewport_size({'width': 1000, 'height': 844})
                expect(self.page.locator('.brand')).to_be_focused()
                expect(self.page.locator('.desktop-nav')).to_be_visible()
                self.assert_no_overflow()

    def test_navigation_focus_follows_viewport_changes(self):
        self.page.set_viewport_size({'width': 390, 'height': 844})
        self.visit()
        self.page.locator('.menu-toggle').click()
        self.page.locator('#mobile-nav a[href="#services"]').focus()
        self.page.set_viewport_size({'width': 1000, 'height': 844})
        expect(self.page.locator('.desktop-nav a[href="#services"]')).to_be_focused()
        self.page.set_viewport_size({'width': 390, 'height': 844})
        expect(self.page.locator('.menu-toggle')).to_be_focused()
        self.page.locator('.menu-toggle').click()
        self.page.locator('#mobile-nav a[href="#contact"]').focus()
        self.page.set_viewport_size({'width': 1000, 'height': 844})
        expect(self.page.locator('.header-contact')).to_be_focused()

    def test_active_case_navigation_survives_unlisted_section(self):
        self.visit('projects/testops-copilot.html')
        self.page.locator('#results').evaluate('el => el.scrollIntoView({block: "start"})')
        expect(self.page.locator('.desktop-nav a[href="#states"]')).to_have_attribute('aria-current', 'location')

    def test_brief_text_is_not_executed_persisted_or_sent(self):
        outgoing = []
        self.page.on('request', lambda request: outgoing.append({'url': request.url, 'body': request.post_data or ''}))
        self.visit('#project-brief')
        marker = '<img src=x onerror="window.injected=true">PRIVATE-AUDIT-TEXT'
        self.page.locator('#brief-goal').fill(marker)
        self.assertIn(marker, self.page.locator('#brief-message').input_value())
        self.assertFalse(self.page.evaluate('Boolean(window.injected)'))
        self.assertNotIn('PRIVATE-AUDIT-TEXT', self.page.evaluate('JSON.stringify(localStorage) + JSON.stringify(sessionStorage)'))
        self.assertNotIn('PRIVATE-AUDIT-TEXT', json.dumps(outgoing))
        self.assertEqual(self.page.locator('.brief-telegram').get_attribute('href'), 'https://t.me/rove63')

    def test_layout_and_assets_in_both_themes(self):
        failures = []
        self.page.on('response', lambda response: failures.append(response.url) if response.status >= 400 else None)
        for width in (320, 390, 760, 1440):
            for path in PAGES:
                with self.subTest(width=width, path=path):
                    self.page.set_viewport_size({'width': width, 'height': 1000})
                    self.visit(path)
                    for theme in ('light', 'dark'):
                        self.page.locator('.theme-toggle').click()
                        expect(self.page.locator('html')).to_have_attribute('data-theme', theme)
                        self.assertEqual(self.page.locator('html').evaluate('el => getComputedStyle(el).backgroundColor'),
                                         'rgb(246, 246, 242)' if theme == 'light' else 'rgb(16, 17, 19)')
                        self.assert_no_overflow()
                    for image in self.page.locator('img[src]').all():
                        image.scroll_into_view_if_needed()
                        expect(image).to_have_js_property('complete', True)
                    self.assertTrue(self.page.evaluate('Array.from(document.images).every(img => !img.getAttribute("src") || img.naturalWidth > 0)'))
        self.assertEqual(failures, [])

    def test_testops_case_is_reachable_and_links_to_related_work(self):
        self.visit()
        self.page.locator('.project-case-link[href="./projects/testops-copilot.html"]').focus()
        self.page.keyboard.press('Enter')
        expect(self.page.locator('h1')).to_have_text('TestOpsCopilot.')
        self.page.locator('.desktop-nav a[href="#architecture"]').click()
        expect(self.page.locator('#architecture')).to_be_focused()
        expect(self.page.locator('#architecture .request-flow li')).to_have_count(4)
        self.page.locator('.case-related a').click()
        expect(self.page).to_have_url(self.base + 'projects/commit-to-learn.html')
        self.page.locator('.case-related a').click()
        expect(self.page).to_have_url(self.base + 'projects/testops-copilot.html')
        self.page.locator('.case-contact .button').click()
        expect(self.page).to_have_url(self.base + 'brief.html?format=automation&example=testops#project-brief')
        expect(self.page.locator('.brief-builder')).to_be_visible()
        expect(self.page.locator('#brief-type')).to_have_value('automation')

    def test_testops_mobile_navigation_and_static_content_without_javascript(self):
        context = self.browser.new_context(java_script_enabled=False, viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
        try:
            page = context.new_page()
            page.goto(self.base + 'projects/testops-copilot.html')
            page.locator('#mobile-nav a[href="#states"]').click()
            expect(page.locator('.task-states dt')).to_have_count(4)
            expect(page.locator('.task-state[data-state="completed"]')).to_have_text('completed')
            expect(page.locator('.task-states')).to_be_visible()
            page.locator('.case-return').click()
            expect(page).to_have_url(self.base + 'index.html#projects')
            expect(page.locator('#projects')).to_be_visible()
        finally:
            context.close()

    def test_homepage_product_showcase_and_current_page(self):
        self.page.set_viewport_size({'width': 320, 'height': 850})
        self.visit()
        expect(self.page.locator('.lab-showcase-link')).to_have_count(6)
        expect(self.page.locator('.hero-direct-contact')).to_have_attribute('href', 'https://t.me/rove63')
        self.assert_no_overflow()
        self.page.locator('.lab-preview-chistivo').click()
        expect(self.page).to_have_url(self.base + 'products.html#chistivo')
        expect(self.page.locator('#mobile-nav a[aria-current="page"]')).to_have_attribute('href', './products.html')
        self.page.set_viewport_size({'width': 1440, 'height': 900})
        expect(self.page.locator('.desktop-nav a[aria-current="page"]')).to_be_visible()
        self.page.locator('#studhub-editor').scroll_into_view_if_needed()
        expect(self.page.locator('.desktop-nav a[aria-current="page"]')).to_have_attribute('href', './products.html')
        self.assert_no_overflow()
        no_js = self.browser.new_context(java_script_enabled=False, viewport={'width': 390, 'height': 844})
        try:
            page = no_js.new_page()
            page.goto(self.base)
            page.locator('.lab-preview-tender-hunter').click()
            expect(page).to_have_url(self.base + 'products.html#tender-hunter')
            expect(page.locator('#mobile-nav a[aria-current="page"]')).to_be_visible()
        finally:
            no_js.close()

    def test_product_lab_artwork_and_keyboard_navigation(self):
        for width in (320, 1440):
            self.page.set_viewport_size({'width': width, 'height': 850})
            self.visit('products.html')
            expect(self.page.locator('.lab-visual')).to_have_count(6)
            for artwork in self.page.locator('.lab-visual').all():
                expect(artwork).to_have_attribute('aria-hidden', 'true')
                expect(artwork.locator('svg')).to_have_attribute('focusable', 'false')
                expect(artwork).to_be_visible()
            self.assert_no_overflow()
            jump = self.page.locator('.directory a[href="#tender-hunter"]')
            jump.focus()
            self.page.keyboard.press('Enter')
            expect(self.page.locator('#tender-hunter')).to_be_focused()
            expect(self.page.locator('#tender-hunter')).to_have_attribute('aria-labelledby', 'tender-hunter-title')
            self.page.locator('#tender-hunter .lab-tech summary').click()
            expect(self.page.locator('#tender-hunter .lab-tech p')).to_be_visible()
            self.assert_accessible()

    def test_product_lab_scenarios_and_brief(self):
        self.page.set_viewport_size({'width': 320, 'height': 850})
        self.visit('products.html')
        expect(self.page.locator('.lab-card')).to_have_count(6)
        for card in self.page.locator('.lab-card').all():
            expect(card.locator('.lab-flow li')).to_have_count(4)
            expect(card.locator('.lab-flow')).to_contain_text('не скриншот')
        self.assert_no_overflow()
        self.page.locator('#chistivo .lab-tech summary').click()
        expect(self.page.locator('#chistivo .lab-tech p')).to_be_visible()
        self.page.locator('#chistivo .lab-actions .button').click()
        expect(self.page.locator('#brief-type')).to_have_value('mini-apps')
        no_js = self.browser.new_context(java_script_enabled=False, viewport={'width': 390, 'height': 844})
        try:
            page = no_js.new_page()
            page.goto(self.base + 'products.html')
            expect(page.locator('#tender-hunter .lab-flow li')).to_have_count(4)
            page.locator('#tender-hunter .lab-tech summary').click()
            expect(page.locator('#tender-hunter .lab-tech p')).to_be_visible()
        finally:
            no_js.close()

    def test_case_demo_without_javascript(self):
        page = self.browser.new_page(java_script_enabled=False, viewport={'width': 320, 'height': 850})
        try:
            for path in PAGES:
                if not path.startswith('product-'):
                    continue
                with self.subTest(path=path):
                    page.goto(self.base + path)
                    controls = page.locator('.case-demo input')
                    expect(controls).to_have_count(4)
                    controls.first.focus()
                    for i in range(4):
                        if i:
                            page.keyboard.press('ArrowRight')
                        expect(controls.nth(i)).to_be_checked()
                        frame = page.locator('.demo-frame:visible')
                        expect(frame).to_have_count(1)
                        expect(frame).to_have_id(f'example-{i + 1}')
                        self.assertFalse(page.evaluate('document.documentElement.scrollWidth > innerWidth'))
                    # Native radio groups stop at the edge in WebKit.
                    for i in (2, 1, 0):
                        page.keyboard.press('ArrowLeft')
                        expect(controls.nth(i)).to_be_checked()
        finally:
            page.close()

    def test_case_demo_mouse_and_themes(self):
        for width in (390, 1440):
            self.page.set_viewport_size({'width': width, 'height': 850})
            for path in PAGES:
                if not path.startswith('product-'):
                    continue
                with self.subTest(path=path, width=width):
                    self.visit(path)
                    for theme in ('dark', 'light'):
                        if self.page.locator('html').get_attribute('data-theme') != theme:
                            self.page.locator('.theme-toggle').click()
                        for i in range(1, 5):
                            self.page.locator(f'label[for="demo-{i}"]').click()
                            expect(self.page.locator(f'#demo-{i}')).to_be_checked()
                            expect(self.page.locator('.demo-frame:visible')).to_have_id(f'example-{i}')
                            expect(self.page.locator('.demo-frame:visible strong')).to_have_css('color', 'rgb(255, 255, 255)')
                            self.assert_no_overflow()

    def test_product_case_routes_and_context(self):
        self.page.set_viewport_size({'width': 390, 'height': 850})
        for slug in ('vexlo', 'zadly', 'support', 'chistivo', 'tender-hunter', 'studhub-editor'):
            with self.subTest(slug=slug):
                self.visit('products.html')
                self.page.locator(f'#{slug} .lab-case-link').click()
                expect(self.page).to_have_url(self.base + f'product-{slug}.html')
                expect(self.page.locator('h1')).to_be_visible()
                expect(self.page.locator('.product-detail-grid .lab-flow li')).to_have_count(4)
                expect(self.page.locator('.product-related li')).to_have_count(5)
                expect(self.page.locator('.product-limits')).to_be_visible()
                self.assert_no_overflow()
                self.page.locator('.product-context .button').click()
                expect(self.page.locator('#brief-example')).to_have_value(slug)

    def test_case_sharing(self):
        self.page.add_init_script('''
            Object.defineProperty(navigator, 'share', {value: async data => {
                if (window.failure) throw new DOMException('Unavailable', window.failure);
                window.shared = data;
            }});
            Object.defineProperty(navigator, 'clipboard', {value: {writeText: async text => {
                if (window.failure) throw new Error('Denied');
                window.copied = text;
            }}});
        ''')
        root = 'https://peetkaa63.github.io/peetkaa63/'
        for width in (390, 1440):
            self.page.set_viewport_size({'width': width, 'height': 850})
            for path in ('svodka.html', 'projects/commit-to-learn.html', 'projects/testops-copilot.html'):
                with self.subTest(path=path, width=width):
                    self.page.goto(self.base + path + '?ref=test#scenario')
                    expect(self.page.locator('#scenario')).to_be_in_viewport()
                    url = root + path
                    expect(self.page.locator('link[rel=canonical]')).to_have_attribute('href', url)
                    for key, value in {
                        'url': url, 'image': root + f'assets/social-{Path(path).stem}.png',
                        'image:width': '1200', 'image:height': '630',
                    }.items():
                        expect(self.page.locator(f'meta[property="og:{key}"]')).to_have_attribute('content', value)
                    share = self.page.get_by_role('button', name='Поделиться кейсом')
                    share.press('Enter')
                    self.assertEqual(self.page.evaluate('window.shared'), {
                        'url': url + '#scenario', 'title': self.page.title(),
                    })
                    copy = self.page.get_by_role('button', name='Скопировать ссылку')
                    copy.press('Space')
                    expect(self.page.locator('#share-status')).to_contain_text('скопирована')
                    self.assertEqual(self.page.evaluate('window.copied'), url + '#scenario')
                    self.assert_no_overflow()
                    self.assert_accessible()
                    self.page.evaluate("window.failure = 'AbortError'")
                    share.click()
                    expect(self.page.locator('#share-status')).to_be_empty()
                    manual = self.page.locator('#share-url')
                    expect(manual).to_be_hidden()
                    copy.click()
                    expect(manual).to_be_focused()
                    expect(manual).to_have_value(url + '#scenario')
                    self.page.evaluate("window.failure = 'NotAllowedError'")
                    share.press('Enter')
                    expect(self.page.locator('#share-status')).to_contain_text('Не удалось поделиться')
                    expect(manual).to_be_focused()
                    self.assert_no_overflow()

    def test_manual_case_link(self):
        self.page.add_init_script('''
            for (const key of ['share', 'clipboard'])
                Object.defineProperty(navigator, key, {value: undefined});
        ''')
        self.page.goto(self.base + 'svodka.html#scenario')
        expect(self.page.locator('.case-share button:visible')).to_have_count(0)
        expect(self.page.get_by_role('textbox', name='Прямая ссылка на демо')).to_have_value(
            'https://peetkaa63.github.io/peetkaa63/svodka.html#scenario')

    def test_scenario_to_local_draft_by_keyboard(self):
        for width in (390, 1440):
            self.page.set_viewport_size({'width': width, 'height': 850})
            for index, (key, fmt, term) in enumerate((
                ('svodka', 'automation', 'прайсы'),
                ('learn', 'api', 'Преподаватель'),
                ('testops', 'automation', 'генерацию'),
            )):
                with self.subTest(width=width, key=key):
                    self.page.goto(self.base + ('projects.html' if width == 390 else 'index.html'))
                    self.page.locator('.scenario-links a').nth(index).press('Enter')
                    expect(self.page.locator('#scenario')).to_be_in_viewport()
                    if key == 'svodka':
                        self.page.locator('input').first.fill('2')
                        expect(self.page.locator('output')).to_contain_text('750')
                        expect(self.page.locator('#note')).to_contain_text('30')
                    else:
                        for summary in self.page.locator('#scenario summary').all():
                            summary.press('Space')
                            expect(summary.locator('..').locator('p')).to_be_visible()
                        expect(self.page.locator('.scenario-actions .text-link')).to_have_attribute('href', '../resume.html')
                    self.assert_no_overflow()
                    self.page.locator('main a[href*="example="]').first.press('Enter')
                    expect(self.page.locator('#brief-type')).to_have_value(fmt)
                    expect(self.page.locator('#brief-example')).to_have_value(key)
                    self.page.locator('.brief-starter').press('Enter')
                    expect(self.page.locator('#brief-goal')).to_be_focused()
                    draft = self.page.locator('#brief-message').input_value()
                    self.assertIn(term, draft)
                    with self.page.expect_download() as downloaded:
                        self.page.locator('.brief-download').press('Enter')
                    self.assertEqual(downloaded.value.path().read_text(encoding='utf-8'), draft)
                    self.assert_no_overflow()

    def test_flagship_brief_links_preserve_example_and_format(self):
        self.page.set_viewport_size({'width': 390, 'height': 850})
        for card, fmt, example, name in (
            ('meet', 'mini-apps', 'studmeet', 'StudMeet'),
            ('clean', 'mini-apps', 'chistivo', 'Чистиво'),
            ('tender', 'web', 'tender-hunter', 'Tender Hunter'),
        ):
            with self.subTest(card=card):
                self.visit()
                self.page.locator(f'.flagship-{card} .flagship-actions a').last.click()
                expect(self.page.locator('#brief-type')).to_have_value(fmt)
                expect(self.page.locator('#brief-example')).to_have_value(example)
                expect(self.page.locator('#brief-progress')).to_contain_text('Заполнено полей: 2 из')
                self.assertIn(f'Пример проекта: {name}', self.page.locator('#brief-message').input_value())
                self.assert_no_overflow()

    def test_optional_task_starters_preserve_edits(self):
        for path in ('index.html', 'brief.html'):
            self.visit(path + '?example=chistivo#project-brief')
            goal = self.page.locator('#brief-goal')
            action = self.page.locator('.brief-starter')
            example = self.page.locator('#brief-example')
            for slug in ('studmeet', 'predlozhka', 'testops', 'chistivo', 'support', 'vexlo', 'zadly', 'studhub-editor', 'tender-hunter'):
                example.select_option(slug)
                expect(goal).to_have_value('')
                action.click()
                expect(goal).to_be_focused()
                self.assertGreater(len(goal.input_value()), 50)
                self.assertIn(goal.input_value(), self.page.locator('#brief-message').input_value())
                action.click()
                expect(goal).to_have_value('')
            action.click()
            previous = goal.input_value()
            example.select_option('testops')
            self.assertNotEqual(goal.input_value(), previous)
            self.assertIn('генерацию тестов', goal.input_value())
            draft = self.page.locator('#brief-message').input_value()
            self.assertIn(goal.input_value(), draft)
            self.assertNotIn(previous, draft)
            goal.fill('Своя задача')
            example.select_option('support')
            expect(action).to_be_hidden()
            expect(goal).to_have_value('Своя задача')
            goal.fill('')
            example.select_option('')
            expect(action).to_be_hidden()

    def test_product_brief_context_and_private_progress(self):
        self.page.set_viewport_size({'width': 390, 'height': 850})
        self.visit('products.html')
        self.page.locator('#chistivo .lab-actions .button').click()
        expect(self.page.locator('#brief-type')).to_have_value('mini-apps')
        expect(self.page.locator('#brief-example')).to_have_value('chistivo')
        expect(self.page.locator('#brief-progress')).to_contain_text('Заполнено полей: 2 из')
        requests = []
        self.page.on('request', lambda request: requests.append(request.url))
        self.page.locator('#brief-goal').fill('Локальный черновик')
        expect(self.page.locator('#brief-progress')).to_contain_text('Заполнено полей: 3 из')
        self.assertIn('Пример проекта: Чистиво', self.page.locator('#brief-message').input_value())
        self.page.locator('.brief-overview a').click()
        expect(self.page.locator('#brief-message')).to_be_focused()
        self.page.locator('#brief-example').select_option('')
        expect(self.page.locator('#brief-progress')).to_contain_text('Заполнено полей: 2 из')
        self.assertNotIn('Пример проекта:', self.page.locator('#brief-message').input_value())
        self.assertNotIn('Локальный черновик', self.page.evaluate('JSON.stringify([localStorage, sessionStorage, location.href])'))
        self.assertEqual(self.page.locator('.brief-telegram').get_attribute('href'), 'https://t.me/rove63')
        self.assertEqual(requests, [])
        self.assert_no_overflow()

    def test_product_brief_context_rejects_unknown_and_duplicate_values(self):
        for query in ('?example=unknown#project-brief',
                      '?example=%3Cscript%3E#project-brief',
                      '?example=chistivo&example=zadly#project-brief',
                      '?example=chistivo'):
            with self.subTest(query=query):
                self.visit('brief.html' + query)
                expect(self.page.locator('#brief-example')).to_have_value('')
        self.visit('brief.html?example=chistivo#project-brief')
        self.page.locator('#brief-example').select_option('zadly')
        self.page.evaluate('window.dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true}))')
        expect(self.page.locator('#brief-example')).to_have_value('zadly')
        self.assertIn('Пример проекта: Zadly', self.page.locator('#brief-message').input_value())

    def test_brief_contextual_hints_and_local_text_export(self):
        for path in ('#project-brief', 'brief.html#project-brief'):
            with self.subTest(path=path):
                self.page.set_viewport_size({'width': 390, 'height': 850})
                self.visit(path)
                goal = self.page.locator('#brief-goal')
                goal.fill('Telegram-бот для заявок — проверка 😀 <test>')
                selector = self.page.locator('#brief-type')
                options = selector.locator('option').evaluate_all('items => items.map(item => item.value)')
                hints = set()
                for value in options:
                    selector.select_option(value)
                    hints.add(self.page.locator('#brief-goal-hint').inner_text())
                    expect(goal).to_have_value('Telegram-бот для заявок — проверка 😀 <test>')
                self.assertEqual(len(hints), len(options))
                draft = self.page.locator('#brief-message')
                self.page.locator('.brief-select').click()
                expect(draft).to_be_focused()
                self.assertTrue(draft.evaluate('el => el.selectionEnd - el.selectionStart === el.value.length'))
                with self.page.expect_download() as downloaded:
                    self.page.locator('.brief-download').click()
                download = downloaded.value
                self.assertEqual(download.suggested_filename, 'brief-petr-kabanov.txt')
                self.assertEqual(download.path().read_text(encoding='utf-8'), draft.input_value())
                expect(self.page.locator('.brief-telegram')).to_have_attribute('href', 'https://t.me/rove63')
                self.assert_no_overflow()

    def test_short_brief_keeps_optional_details_and_draft(self):
        for path in ('#project-brief', 'brief.html#project-brief'):
            with self.subTest(path=path):
                self.page.set_viewport_size({'width': 390, 'height': 844})
                self.visit(path)
                summary = self.page.locator('.brief-extra-fields > summary')
                expect(self.page.locator('#brief-goal')).to_be_visible()
                expect(self.page.locator('#brief-budget')).to_be_hidden()
                self.page.locator('#brief-goal').fill('Нужен бот для заявок')
                self.assertIn('Нужен бот для заявок', self.page.locator('#brief-message').input_value())
                summary.focus()
                summary.press('Enter')
                self.page.locator('#brief-budget').fill('100000 ₽')
                self.page.get_by_label('Личный кабинет', exact=True).check()
                summary.click()
                expect(self.page.locator('#brief-budget')).to_be_hidden()
                message = self.page.locator('#brief-message').input_value()
                self.assertIn('100000 ₽', message)
                self.assertIn('Личный кабинет', message)
                summary.click()
                expect(self.page.locator('#brief-budget')).to_have_value('100000 ₽')
                self.assert_no_overflow()

    def test_commercial_service_to_private_telegram_draft(self):
        self.visit('services.html')
        formats = self.page.locator('article .button').evaluate_all(
            "links => links.map(link => new URL(link.href).searchParams.get('format'))")
        self.assertEqual(len(set(formats)), 12)
        self.page.locator('#mini-apps .button').click()
        expect(self.page.locator('#brief-type')).to_have_value('mini-apps')
        self.assertTrue(set(formats) <= set(self.page.locator('#brief-type option').evaluate_all(
            'items => items.map(item => item.value)')))
        requests = []
        self.page.on('request', lambda request: requests.append(request.url))
        self.page.locator('.brief-extra-fields > summary').click()
        self.page.get_by_label('Личный кабинет', exact=True).check()
        self.page.get_by_label('Уведомления', exact=True).check()
        for key in ('design', 'auth', 'admin', 'integrations', 'payments', 'support'):
            self.page.locator('#brief-' + key).select_option(index=1)
        self.page.locator('#brief-extra').fill('<private-draft>')
        message = self.page.locator('#brief-message').input_value()
        for value in ('Telegram Mini App', 'Функции: Личный кабинет, Уведомления', 'Готов', 'По email', 'Нужна',
                      'CRM', 'Разовая оплата', 'Регулярная', '<private-draft>'):
            self.assertIn(value, message)
        self.assertEqual(self.page.locator('.brief-telegram').get_attribute('href'), 'https://t.me/rove63')
        self.assertNotIn('private-draft', self.page.evaluate('JSON.stringify([localStorage, sessionStorage, location.href])'))
        self.assertEqual(requests, [])

    def test_homepage_case_index_routes(self):
        self.visit()
        links = self.page.locator('.hero-case-index .hero-proof-link')
        expect(links).to_have_count(3)
        expected = ('./projects/studhubmeet.html', './product-chistivo.html',
                    './product-tender-hunter.html')
        for index, href in enumerate(expected):
            expect(links.nth(index)).to_have_attribute('href', href)
        expect(self.page.locator('.hero-catalogue-link')).to_have_attribute('href', './projects.html')
        expect(self.page.locator('.hero-case-direct a').first).to_have_attribute(
            'href', 'https://t.me/studhubmeet_bot')
        self.page.locator('.hero-catalogue-link').click()
        expect(self.page).to_have_url(self.base + 'projects.html')
        expect(self.page.locator('.project-directory a')).to_have_count(11)

    def test_project_directory_search_combines_filters_and_keeps_case_cards(self):
        for width in (320, 820, 1440):
            with self.subTest(width=width):
                self.page.set_viewport_size({'width': width, 'height': 850})
                self.visit('projects.html')
                query = self.page.locator('#project-search-input')
                group = self.page.locator('#project-search-group')
                reset = self.page.locator('.project-search-reset')
                rows = self.page.locator('.project-directory-group li:visible')
                expect(rows).to_have_count(11)
                for term, count in (('STUDHUBMEET', 1), ('учёт', 1), ('учет', 1),
                                    ('телеграм бот', 5), ('telegram mini app', 2), ('MiniApp', 2), ('MiniApps', 2),
                                    ('no-match-123', 0)):
                    query.fill(term)
                    expect(rows).to_have_count(count)
                    expect(self.page.locator('.project-search-status')).to_have_text(
                        f'Показано {count} из 11 проектов')
                expect(self.page.locator('.project-search-empty')).to_be_visible()
                expect(self.page.locator('.project-card')).to_have_count(5)
                reset.click()
                expect(query).to_be_focused()
                group.select_option('directory-learning')
                expect(rows).to_have_count(2)
                query.fill('бот')
                expect(rows).to_have_count(1)
                reset.click()
                expect(rows).to_have_count(11)
                self.assert_no_overflow()

    def test_contact_landing_copy_and_customer_routes(self):
        self.page.add_init_script("""Object.defineProperty(navigator, 'clipboard', {
            configurable: true, value: {writeText: async text => {window.copiedContact = text;}}
        })""")
        for width in (320, 820, 1440):
            with self.subTest(width=width):
                self.page.set_viewport_size({'width': width, 'height': 850})
                self.visit('contacts.html')
                expect(self.page.locator('.contact-intent')).to_have_count(2)
                expect(self.page.locator('.contact-channel-handle a')).to_have_attribute('href', 'https://t.me/rove63')
                expect(self.page.locator('.contact-intent a[href="./brief.html#project-brief"]')).to_be_visible()
                expect(self.page.locator('.contact-intent a[href="./resume.html"]')).to_be_visible()
                self.page.locator('.contact-copy').click()
                self.assertEqual(self.page.evaluate('window.copiedContact'), '@rove63')
                expect(self.page.locator('#contact-copy-status')).to_contain_text('Имя скопировано')
                self.assert_no_overflow()

    def test_hero_opens_brief_and_focuses_task(self):
        self.visit()
        expect(self.page.locator('[data-open-brief]')).to_have_accessible_name('Обсудить проект')
        self.page.locator('[data-open-brief]').click()
        expect(self.page.locator('.contact-brief')).to_have_attribute('open', '')
        expect(self.page.locator('#brief-goal')).to_be_focused()
        self.assertEqual(self.page.url, self.base + '#project-brief')

    def test_standalone_resume_screen_and_print(self):
        self.page.add_init_script('window.printCalls = 0; window.print = () => window.printCalls++')
        for width in (320, 800, 1440):
            with self.subTest(width=width):
                self.page.set_viewport_size({'width': width, 'height': 850})
                self.visit('resume.html')
                expect(self.page.locator('.resume-entry')).to_have_count(3)
                expect(self.page.locator('.resume-education')).to_be_visible()
                self.page.locator('.resume-print').click()
                self.assertEqual(self.page.evaluate('window.printCalls'), 1)
                self.assert_no_overflow()
                for theme in ('dark', 'light'):
                    self.page.emulate_media(media='screen')
                    if self.page.locator('html').get_attribute('data-theme') != theme:
                        self.page.locator('.theme-toggle').click()
                    self.page.emulate_media(media='print')
                    expect(self.page.locator('.resume-contact')).to_be_hidden()
                    expect(self.page.locator('.profile-print-links a')).to_have_count(2)
                    expect(self.page.locator('.profile-print-links')).to_be_visible()
                    expect(self.page.locator('.skills-grid')).to_be_visible()
                    expect(self.page.locator('.resume-education')).to_be_visible()
                    self.assertEqual(self.page.locator('html').evaluate('el => getComputedStyle(el).colorScheme'), 'light')
                self.page.emulate_media(media='screen')

    def test_personal_story_is_consistent_across_pages(self):
        for path in ('#about', 'about.html'):
            for width in (320, 820, 1440):
                with self.subTest(path=path, width=width):
                    self.page.set_viewport_size({'width': width, 'height': 850})
                    self.visit(path)
                    expect(self.page.locator('.personal-journey-list li')).to_have_count(3)
                    expect(self.page.locator('.personal-signature')).to_be_visible()
                    expect(self.page.locator('.personal-identity h2')).to_be_visible()
                    expect(self.page.locator('.personal-principles')).to_be_visible()
                    for link in self.page.locator('.personal-identity a, .personal-dossier a').all():
                        link.focus()
                        expect(link).to_be_focused()
                    self.assert_no_overflow()

    def test_print_profile_keeps_resume_content_in_both_themes(self):
        self.page.add_init_script('window.printCalls = 0; window.print = () => window.printCalls++')
        self.visit()
        controls = self.page.locator('[data-print-profile]')
        expect(controls).to_have_count(2)
        for control in controls.all():
            control.click()
        self.assertEqual(self.page.evaluate('window.printCalls'), 2)
        for theme in ('dark', 'light'):
            with self.subTest(theme=theme):
                self.page.emulate_media(media='screen')
                if self.page.locator('html').get_attribute('data-theme') != theme:
                    self.page.locator('.theme-toggle').click()
                self.page.emulate_media(media='print')
                expect(self.page.locator('.site-header')).to_be_hidden()
                for control in controls.all():
                    expect(control).to_be_hidden()
                expect(self.page.locator('.contact-brief')).to_be_hidden()
                expect(self.page.locator('.backend-console')).to_be_hidden()
                expect(self.page.locator('.hero-title')).to_be_visible()
                expect(self.page.locator('.hero-facts')).to_be_visible()
                expect(self.page.locator('.skills-grid')).to_be_visible()
                expect(self.page.locator('.profile-print-links a')).to_have_count(2)
                expect(self.page.locator('.profile-print-links')).to_be_visible()
                for card in self.page.locator('.project-card').all():
                    expect(card).to_be_visible()
                    expect(card.locator('.project-summary')).to_be_visible()
                self.assertEqual(self.page.locator('body').evaluate('el => getComputedStyle(el).backgroundColor'), 'rgb(255, 255, 255)')
                self.assert_no_overflow()

    def test_commercial_offers_select_all_formats(self):
        self.visit()
        expect(self.page.locator('#services .service-card')).to_have_count(4)
        self.page.locator('[data-brief-type=landing]').click()
        self.page.locator('#brief-goal').fill('Личный кабинет для команды')
        for fmt in ('landing', 'web', 'bot', 'mini-apps', 'automation'):
            with self.subTest(format=fmt):
                self.page.locator(f'#services [data-brief-type="{fmt}"]').click()
                expect(self.page.locator('#brief-type')).to_have_value(fmt)
                expect(self.page.locator('#brief-goal')).to_have_value('Личный кабинет для команды')
                expect(self.page.locator('#brief-goal')).to_be_focused()

    def test_service_preserves_details_and_preselects_format(self):
        self.visit()
        self.page.locator('[data-brief-type=web]').click()
        self.page.locator('#brief-goal').fill('Личный кабинет для команды')
        self.page.locator('[data-brief-type=bot]').click()
        expect(self.page.locator('#brief-type')).to_have_value('bot')
        expect(self.page.locator('#brief-goal')).to_be_focused()
        expect(self.page.locator('#brief-message')).to_have_value('Здравствуйте, Пётр! Хочу обсудить проект.\n\nФормат: Telegram-бот / интеграция\nЗадача: Личный кабинет для команды')
        self.page.locator('[data-open-brief]').click()
        expect(self.page.locator('#brief-type')).to_have_value('bot')
        expect(self.page.locator('#brief-goal')).to_have_value('Личный кабинет для команды')
        self.assertEqual(self.page.locator('.brief-telegram').get_attribute('href'), 'https://t.me/rove63')
        self.assertNotIn('Личный кабинет для команды', self.page.evaluate('JSON.stringify(localStorage)'))

    def test_direct_brief_link_opens_after_load_and_history_navigation(self):
        self.visit('#project-brief')
        expect(self.page.locator('.brief-builder')).to_be_visible()
        self.page.locator('#project-brief').click()
        self.page.evaluate('location.hash = "projects"')
        self.page.evaluate('location.hash = "project-brief"')
        expect(self.page.locator('.brief-builder')).to_be_visible()

    def test_case_format_default_preserves_later_changes_and_restored_fields(self):
        self.visit('?format=web#project-brief')
        expect(self.page.locator('#brief-type')).to_have_value('web')
        self.page.locator('#brief-goal').fill('Нужна интеграция с существующим сервисом')
        self.page.locator('#brief-type').select_option('automation')
        self.page.evaluate('window.dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true}))')
        self.page.locator('[data-open-brief]').click()
        expect(self.page.locator('#brief-type')).to_have_value('automation')
        expect(self.page.locator('#brief-goal')).to_have_value('Нужна интеграция с существующим сервисом')
        self.assertIn('Формат: Автоматизация / AI', self.page.locator('#brief-message').input_value())

    def test_case_format_is_validated_and_requires_a_brief_destination(self):
        for query in ('?format=unknown#project-brief', '?format=%3Cscript%3E#project-brief', '?format=bot'):
            with self.subTest(query=query):
                self.visit(query)
                expect(self.page.locator('#brief-type')).to_have_value('')
                if '#project-brief' in query:
                    expect(self.page.locator('.brief-builder')).to_be_visible()
                else:
                    expect(self.page.locator('.contact-brief')).not_to_have_attribute('open', '')

    def test_mobile_keyboard_navigation_and_escape(self):
        self.page.set_viewport_size({'width': 390, 'height': 844})
        self.visit()
        button = self.page.locator('.menu-toggle')
        button.focus()
        self.page.keyboard.press('Enter')
        self.page.keyboard.press('Tab')
        expect(self.page.locator('#mobile-nav a').first).to_be_focused()
        self.page.keyboard.press('Enter')
        expect(self.page.locator('#mobile-nav')).to_be_hidden()
        expect(self.page.locator('#projects')).to_be_focused()
        self.page.keyboard.press('Tab')
        expect(self.page.locator('.project-jump-nav a').first).to_be_focused()
        self.page.keyboard.press('Enter')
        expect(self.page.locator('#studmeet-project')).to_be_focused()
        self.page.keyboard.press('Tab')
        expect(self.page.locator('#studmeet-project .project-case-link')).to_be_focused()
        self.page.keyboard.press('Tab')
        expect(self.page.locator('#studmeet-project summary')).to_be_focused()
        self.page.keyboard.press('Enter')
        expect(self.page.locator('#studmeet-project .project-detail-content')).to_be_visible()
        self.page.keyboard.press('Tab')
        expect(self.page.locator('#predlozhka-project .project-case-link')).to_be_focused()
        self.page.keyboard.press('Tab')
        expect(self.page.locator('#predlozhka-project summary')).to_be_focused()
        self.page.keyboard.press('Enter')
        expect(self.page.locator('#predlozhka-project .project-detail-content')).to_be_visible()
        button.click()
        self.page.keyboard.press('Escape')
        expect(button).to_be_focused()
        expect(button).to_have_attribute('aria-expanded', 'false')

    def test_project_index_moves_focus_and_keeps_titles_visible(self):
        for width in (320, 600, 760, 1440):
            with self.subTest(width=width):
                self.page.set_viewport_size({'width': width, 'height': 900})
                self.visit()
                for link in self.page.locator('.project-jump-nav a').all():
                    target = self.page.locator(link.get_attribute('href'))
                    link.click()
                    expect(target).to_be_focused()
                    self.assertTrue(target.evaluate('''el => {
                        const r = el.getBoundingClientRect();
                        return r.top >= document.querySelector('.site-header').getBoundingClientRect().bottom;
                    }'''))
                for title in self.page.locator('.project-product .project-heading').all():
                    self.assertTrue(title.evaluate('''el => {
                        const range = document.createRange(); range.selectNodeContents(el);
                        const text = range.getBoundingClientRect();
                        const box = el.getBoundingClientRect();
                        return text.left >= box.left - 1 && text.right <= box.right + 1;
                    }'''), 'Full product names must fit inside their heading')
                self.assert_no_overflow()

    def test_telegram_case_studies_connect_work_contribution_and_contact(self):
        self.page.set_viewport_size({'width': 390, 'height': 844})
        for key, slug in (('studmeet', 'studhubmeet'), ('predlozhka', 'predlozhka-fu')):
            with self.subTest(project=key):
                self.visit()
                self.page.locator(f'#{key}-project .project-case-link').focus()
                self.page.keyboard.press('Enter')
                expect(self.page).to_have_url(self.base + f'projects/{slug}.html')
                self.page.locator('.case-hero .button').click()
                expect(self.page.locator('#contribution')).to_be_focused()
                expect(self.page.locator('#contribution .entity-grid > div')).to_have_count(3)
                self.page.locator('.case-related a').click()
                expect(self.page.locator('h1')).to_be_visible()
                self.page.locator('.case-related a').click()
                self.page.locator('.case-contact .button').click()
                fmt = 'mini-apps' if key == 'studmeet' else 'bot'
                expect(self.page).to_have_url(self.base + f'brief.html?format={fmt}&example={key}#project-brief')
                expect(self.page.locator('#brief-example')).to_have_value(key)
                expect(self.page.locator('.brief-builder')).to_be_visible()
                expect(self.page.locator('#brief-type')).to_have_value(fmt)

    def test_telegram_case_navigation_without_javascript(self):
        context = self.browser.new_context(java_script_enabled=False, viewport={'width': 320, 'height': 900}, reduced_motion='reduce')
        try:
            page = context.new_page()
            for slug in ('studhubmeet', 'predlozhka-fu'):
                with self.subTest(project=slug):
                    page.goto(self.base + f'projects/{slug}.html')
                    expect(page.locator('#mobile-nav')).to_be_visible()
                    page.locator('#mobile-nav a[href="#contribution"]').click()
                    self.assertTrue(page.url.endswith('#contribution'))
                    expect(page.locator('#contribution .entity-grid')).to_be_visible()
                    expect(page.locator('#scenario .request-flow li')).to_have_count(4)
                    page.locator('.case-return').click()
                    self.assertIn('index.html#', page.url)
        finally:
            context.close()

    def test_gallery_keyboard_navigation_and_focus_return(self):
        self.visit()
        preview = self.page.locator('.project-media').first
        preview.focus()
        self.page.keyboard.press('Enter')
        expect(self.page.locator('.project-viewer')).to_be_visible()
        expect(self.page.locator('.viewer-close')).to_be_focused()
        self.page.keyboard.press('ArrowRight')
        expect(self.page.locator('.viewer-counter')).to_have_text('2 из 3')
        self.page.keyboard.press('Escape')
        expect(self.page.locator('.project-viewer')).to_be_hidden()
        expect(preview).to_be_focused()

    def test_gallery_reports_load_failure_and_can_retry(self):
        self.page.route('**/assets/projects/testops.webp', lambda route: route.abort())
        self.visit()
        self.page.locator('.project-media').first.click()
        expect(self.page.locator('.viewer-status')).to_contain_text('Не удалось загрузить')
        expect(self.page.locator('.viewer-image')).to_be_hidden()
        expect(self.page.locator('.viewer-retry')).to_be_visible()
        expect(self.page.locator('.viewer-project')).to_have_attribute('href', self.base + 'projects/testops-copilot.html')
        self.assert_accessible()
        self.page.unroute('**/assets/projects/testops.webp')
        self.page.locator('.viewer-retry').click()
        expect(self.page.locator('.viewer-close')).to_be_focused()
        expect(self.page.locator('.viewer-image')).to_be_visible()
        self.assertTrue(self.page.locator('.viewer-image').evaluate('img => img.complete && img.naturalWidth > 0'))
        expect(self.page.locator('.viewer-load-feedback')).to_be_hidden()
        expect(self.page.locator('.viewer-image-wrap')).to_have_attribute('aria-busy', 'false')

    def test_gallery_project_link_tracks_selected_image(self):
        self.visit()
        self.page.locator('.project-media').first.click()
        expect(self.page.locator('.viewer-project')).to_have_attribute('href', self.base + 'projects/testops-copilot.html')
        self.page.locator('.viewer-next').click()
        expect(self.page.locator('.viewer-project')).to_have_attribute('href', 'https://github.com/savva643/smart-warehouse')
        expect(self.page.locator('.viewer-project')).to_have_attribute('target', '_blank')
        expect(self.page.locator('.viewer-project')).to_have_attribute('rel', 'noopener noreferrer')
        self.page.locator('.viewer-next').click()
        expect(self.page.locator('.viewer-project')).not_to_have_attribute('target', '_blank')
        self.page.locator('.viewer-project').click()
        expect(self.page).to_have_url(self.base + 'projects/commit-to-learn.html')

    def test_gallery_layout_remains_usable_on_small_screens(self):
        for width, height in ((320, 568), (390, 320)):
            for theme in ('dark', 'light'):
                with self.subTest(width=width, height=height, theme=theme):
                    self.page.set_viewport_size({'width': width, 'height': height})
                    self.visit()
                    if self.page.locator('html').get_attribute('data-theme') != theme:
                        self.page.locator('.theme-toggle').click()
                    self.page.locator('.project-media').first.click()
                    expect(self.page.locator('.viewer-image')).to_be_visible()
                    self.assertTrue(self.page.locator('.project-viewer').evaluate('el => el.scrollWidth <= el.clientWidth && el.getBoundingClientRect().top >= 0 && el.getBoundingClientRect().bottom <= innerHeight'))
                    self.page.locator('.viewer-next').click()
                    expect(self.page.locator('.viewer-counter')).to_have_text('2 из 3')
                    self.page.keyboard.press('Escape')
                    expect(self.page.locator('.project-media').first).to_be_focused()

    def test_gallery_ignores_late_image_from_previous_selection(self):
        pending = []
        self.page.route('**/*?gallery-delay=1', lambda route: pending.append(route))
        self.visit()
        self.page.locator('.project-media').first.evaluate('a => a.href += "?gallery-delay=1"')
        self.page.locator('.project-media').first.click()
        expect(self.page.locator('.viewer-status')).to_contain_text('Загружаю')
        expect(self.page.locator('.viewer-image-wrap')).to_have_attribute('aria-busy', 'true')
        self.page.wait_for_function('document.querySelector(".viewer-image").hidden')
        self.page.locator('.viewer-next').click()
        expect(self.page.locator('.viewer-image')).to_be_visible()
        self.assertEqual(len(pending), 1)
        pending[0].fulfill(path=str(ROOT / 'docs/assets/projects/testops.webp'), content_type='image/webp')
        self.page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
        expect(self.page.locator('#viewer-title')).to_have_text('Smart Warehouse')
        expect(self.page.locator('.viewer-image')).to_have_attribute('src', self.base + 'assets/projects/warehouse.webp')

    def test_gallery_swipe_filters_vertical_mouse_and_cancelled_gestures(self):
        self.page.set_viewport_size({'width': 390, 'height': 844})
        self.visit()
        self.page.locator('.project-media').first.click()
        wrap = self.page.locator('.viewer-image-wrap')
        def gesture(dx, dy, pointer='touch', cancelled=False):
            base = {'pointerId': 1, 'pointerType': pointer, 'isPrimary': True}
            wrap.dispatch_event('pointerdown', {**base, 'clientX': 180, 'clientY': 180})
            if cancelled:
                wrap.dispatch_event('pointercancel', base)
            wrap.dispatch_event('pointerup', {**base, 'clientX': 180 + dx, 'clientY': 180 + dy})
        gesture(-100, 0)
        expect(self.page.locator('.viewer-counter')).to_have_text('2 из 3')
        gesture(100, 0)
        expect(self.page.locator('.viewer-counter')).to_have_text('1 из 3')
        gesture(-80, 100)
        gesture(-100, 0, pointer='mouse')
        gesture(-100, 0, cancelled=True)
        expect(self.page.locator('.viewer-counter')).to_have_text('1 из 3')

    def test_gallery_late_error_after_close_does_not_affect_reopened_viewer(self):
        pending = []
        self.page.route('**/*?gallery-delay=1', lambda route: pending.append(route))
        self.visit()
        self.page.locator('.project-media').first.evaluate('a => a.href += "?gallery-delay=1"')
        self.page.locator('.project-media').first.click()
        expect(self.page.locator('.viewer-status')).to_contain_text('Загружаю')
        self.page.keyboard.press('Escape')
        self.page.locator('.project-media').nth(1).click()
        expect(self.page.locator('.viewer-image')).to_be_visible()
        self.assertEqual(len(pending), 1)
        pending[0].abort()
        self.page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
        expect(self.page.locator('.viewer-load-feedback')).to_be_hidden()
        expect(self.page.locator('#viewer-title')).to_have_text('Smart Warehouse')

    def test_clipboard_failure_offers_manual_selection(self):
        self.page.add_init_script('Object.defineProperty(navigator, "clipboard", {value: {writeText: () => Promise.reject(new Error("Denied"))}})')
        self.visit()
        self.page.locator('[data-open-brief]').click()
        self.page.locator('#brief-goal').fill('Автоматизация отчётов')
        self.page.locator('.brief-copy').click()
        expect(self.page.locator('#brief-feedback')).to_contain_text('скопируйте вручную')
        expect(self.page.locator('#brief-message')).to_be_focused()
        expect(self.page.locator('.brief-copy')).to_be_enabled()
        self.assertTrue(self.page.locator('#brief-message').evaluate('el => el.selectionEnd - el.selectionStart === el.value.length'))

    def test_copy_uses_current_message_and_detects_later_edits(self):
        self.page.add_init_script('''
            Object.defineProperty(navigator, 'clipboard', {value: {
                writeText: text => {window.copiedMessage = text; return new Promise(resolve => {window.finishCopy = resolve;});}
            }});
        ''')
        self.visit()
        self.page.locator('[data-open-brief]').click()
        self.page.locator('#brief-goal').fill('Первая версия задачи')
        self.page.locator('.brief-copy').click()
        self.assertEqual(self.page.evaluate('window.copiedMessage'), self.page.locator('#brief-message').input_value())
        self.page.locator('#brief-goal').fill('Уточнённая задача')
        self.page.evaluate('window.finishCopy()')
        expect(self.page.locator('#brief-feedback')).to_contain_text('Сообщение изменилось')
        self.page.locator('.brief-copy').click()
        self.page.evaluate('window.finishCopy()')
        expect(self.page.locator('#brief-feedback')).to_contain_text('Сообщение скопировано')
        self.assertIn('Уточнённая задача', self.page.evaluate('window.copiedMessage'))

    def test_without_clipboard_the_message_can_still_be_selected(self):
        self.page.add_init_script('Object.defineProperty(navigator, "clipboard", {value: undefined})')
        self.visit()
        self.page.locator('[data-open-brief]').click()
        expect(self.page.locator('.brief-copy')).to_be_hidden()
        expect(self.page.locator('#brief-message')).to_be_visible()
        expect(self.page.locator('.brief-telegram')).to_be_visible()

    def test_theme_survives_reload_and_navigation(self):
        self.visit()
        self.page.locator('.theme-toggle').click()
        self.page.reload()
        expect(self.page.locator('html')).to_have_attribute('data-theme', 'light')
        self.visit('projects/commit-to-learn.html')
        expect(self.page.locator('html')).to_have_attribute('data-theme', 'light')
        expect(self.page.locator('meta[name=theme-color]')).to_have_attribute('content', '#f6f6f2')

    def test_theme_survives_pageshow_when_storage_is_blocked(self):
        for block_reads in (False, True):
            with self.subTest(block_reads=block_reads):
                self.page.add_init_script('Storage.prototype.setItem = () => {throw new Error("Blocked")};' + ('Storage.prototype.getItem = () => {throw new Error("Blocked")};' if block_reads else ''))
                self.visit()
                self.page.locator('.theme-toggle').click()
                self.page.evaluate('window.dispatchEvent(new PageTransitionEvent("pageshow", {persisted: true}))')
                expect(self.page.locator('html')).to_have_attribute('data-theme', 'light')

    def test_theme_syncs_between_open_pages(self):
        self.visit()
        other = self.context.new_page()
        other.goto(self.base + 'projects/commit-to-learn.html')
        self.page.locator('.theme-toggle').click()
        expect(other.locator('html')).to_have_attribute('data-theme', 'light')
        other.locator('.theme-toggle').click()
        expect(self.page.locator('html')).to_have_attribute('data-theme', 'dark')

    def test_motion_can_be_disabled_without_hiding_content(self):
        self.page.emulate_media(reduced_motion='no-preference')
        self.visit()
        self.page.locator('.motion-toggle').click()
        expect(self.page.locator('html')).to_have_class('js-ready reduce-motion')
        self.assertTrue(self.page.locator('.reveal').evaluate_all('items => items.every(el => getComputedStyle(el).opacity === "1")'))
        self.page.reload()
        expect(self.page.locator('.motion-toggle')).to_have_attribute('aria-pressed', 'true')

    def test_without_javascript_navigation_and_code_explorer_work(self):
        context = self.browser.new_context(java_script_enabled=False, viewport={'width': 390, 'height': 844}, reduced_motion='reduce')
        try:
            page = context.new_page()
            page.goto(self.base)
            expect(page.locator('#mobile-nav')).to_be_visible()
            page.locator('label[for=backend-data]').click()
            expect(page.locator('#backend-panel-data')).to_be_visible()
            expect(page.locator('#backend-panel-route')).to_be_hidden()
            for link in page.locator('.project-jump-nav a').all():
                target = link.get_attribute('href')
                link.click()
                self.assertTrue(page.url.endswith(target))
                self.assertTrue(page.locator(target).evaluate('''el => {
                    const r = el.getBoundingClientRect();
                    return r.top >= document.querySelector('.site-header').getBoundingClientRect().bottom && r.top < innerHeight;
                }'''))
            page.locator('[data-open-brief]').click()
            page.locator('#project-brief').press('Enter')
            expect(page.locator('.brief-instructions')).to_be_visible()
            expect(page.locator('.contact-actions a')).to_be_visible()
            for control in page.locator('[data-print-profile]').all():
                expect(control).to_be_hidden()
            page.emulate_media(media='print')
            expect(page.locator('.profile-print-links')).to_be_visible()
            expect(page.locator('.skills-grid')).to_be_visible()
            expect(page.locator('#studmeet-title')).to_be_visible()
            expect(page.locator('.contact-brief')).to_be_hidden()
        finally:
            context.close()


if __name__ == '__main__':
    unittest.main()
