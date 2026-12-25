"""Keep the published Product Lab in sync with its source catalogue."""
import json
import re
import unittest

from build_studio import DOCS, PRODUCTS, PRODUCT_FLOWS, PRODUCT_VISUALS, PRODUCT_CASES, lab, product_visual, product_case, render_page, project_directory, service_catalogue, SERVICE_GROUPS, grouped_services, PRODUCT_STEP_DETAILS, PRODUCT_DISCOVERY, product_steps, product_discovery, contact_landing, resume_profile, fragment
from services import SERVICES


class ProductCatalogueTest(unittest.TestCase):
    def test_homepage_structured_graph_matches_canonical_and_is_not_inherited(self):
        home = (DOCS / "index.html").read_text(encoding="utf-8")
        canonical = re.search(r'rel="canonical" href="([^"]+)"', home)[1]
        block = re.search(r'<script id="homepage-structured-data" type="application/ld\+json">(.*?)</script>', home, re.S)
        graph = json.loads(block[1])["@graph"]
        person, website = graph
        self.assertEqual((person["@type"], website["@type"]), ("Person", "WebSite"))
        self.assertEqual(person["url"], canonical)
        self.assertEqual(website["url"], canonical)
        self.assertEqual(website["publisher"]["@id"], person["@id"])
        for slug in ("product-tender-hunter", "resume", "contacts"):
            self.assertNotIn('id="homepage-structured-data"', render_page(slug, "Title", "Description", ""))

    def test_shared_footer_is_consistent_and_links_resolve(self):
        footer = fragment("<footer", "</footer>") + "</footer>"
        self.assertIn('class="site-footer footer-editorial"', footer)
        for path in DOCS.rglob("*.html"):
            with self.subTest(path=path):
                page = path.read_text(encoding="utf-8")
                expected = footer
                if path.parent != DOCS:
                    expected = (footer.replace('href="./', 'href="../')
                                .replace('href="#top"', 'href="#overview"')
                                .replace('>Наверх <', '>В начало кейса <'))
                self.assertIn(expected, page)
                self.assertEqual(page.count('id="footer-invitation-title"'), 1)
                for href in re.findall(r'href="([^"]+)"', expected):
                    if href.startswith(("./", "../")):
                        name, _, anchor = href.partition("#")
                        target = path.parent / name
                        self.assertTrue(target.is_file(), href)
                        if anchor:
                            self.assertIn(f'id="{anchor}"', target.read_text(encoding="utf-8"))
                    elif href.startswith("#"):
                        self.assertIn(f'id="{href[1:]}"', page)

    def test_published_catalogue_matches_generator(self):
        self.assertIn(lab(), (DOCS / "products.html").read_text(encoding="utf-8"))

    def test_project_directory_covers_all_published_work(self):
        directory = project_directory()
        page = (DOCS / "projects.html").read_text(encoding="utf-8")
        self.assertIn(directory, page)
        targets = re.findall(r'href="([^"]+)"', directory)
        anchors = {"#studmeet-project", "#predlozhka-project", "#testops-project",
                   "#warehouse-project", "#learn-project"}
        expected = anchors | {f"./product-{row[0]}.html" for row in PRODUCTS}
        self.assertEqual(len(targets), len(set(targets)))
        self.assertEqual(set(targets), expected)
        for target in targets:
            if target.startswith("#"):
                self.assertIn(f'id="{target[1:]}"', page)
            else:
                self.assertTrue((DOCS / target).is_file())

    def test_grouped_services_match_published_catalogue(self):
        page = (DOCS / "services.html").read_text(encoding="utf-8")
        generated = "\n".join(line.rstrip() for line in service_catalogue().splitlines())
        self.assertIn(generated, page)
        slugs = [slug for _, _, _, members in SERVICE_GROUPS for slug in members]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual(set(slugs), {service.slug for service in SERVICES})
        self.assertEqual(re.findall(r'<article class="tile" id="([^"]+)"', generated), slugs)
        formats = re.findall(r'format=([^#"]+)#project-brief', generated)
        self.assertEqual(set(formats), {"bot" if slug == "telegram" else slug for slug in slugs})
        self.assertEqual(len(formats), len(slugs))
        with self.assertRaises(ValueError):
            grouped_services({})
        with self.assertRaises(ValueError):
            grouped_services({**dict.fromkeys(slugs, ""), "unexpected": ""})

    def test_case_details_and_discovery_cover_all_products(self):
        slugs = {row[0] for row in PRODUCTS}
        self.assertEqual(set(PRODUCT_STEP_DETAILS), slugs)
        self.assertEqual(set(PRODUCT_DISCOVERY), slugs)
        for slug in slugs:
            steps = product_steps(slug)
            discovery = product_discovery(slug)
            self.assertEqual(steps.count('class="case-step-number"'), 4)
            self.assertEqual(discovery.count('<li>'), 3)
            html = (DOCS / f"product-{slug}.html").read_text(encoding="utf-8")
            self.assertIn(steps, html)
            self.assertIn(discovery, html)

    def test_contact_landing_matches_generator_and_routes(self):
        description = "Я Пётр Кабанов, работаю онлайн из Москвы. В Telegram можно обсудить разработку, сотрудничество или вакансию."
        page = (DOCS / "contacts.html").read_text(encoding="utf-8")
        self.assertEqual(page, render_page("contacts", "Контакты", description, contact_landing()))
        body = contact_landing()
        for href in ("https://t.me/rove63", "./brief.html#project-brief",
                     "./projects.html", "./resume.html", "https://github.com/peetkaa63"):
            self.assertIn(f'href="{href}"', body)
        self.assertIn('data-copy="@rove63"', body)

    def test_resume_uses_shared_skills_and_preserves_project_evidence(self):
        skills = fragment('<div class="skills-section', '<div class="engineering">')
        body = resume_profile(skills)
        description = "Москва · Финансовый университет. Разрабатываю веб-приложения, Telegram-сервисы и API. В командных проектах работаю над серверной логикой и интеграциями."
        page = (DOCS / "resume.html").read_text(encoding="utf-8")
        self.assertEqual(page, render_page("resume", "Пётр Кабанов · веб-разработчик", description, body))
        self.assertEqual(body.count('class="resume-entry"'), 3)
        self.assertIn('id="skills-title"', body)
        self.assertIn('id="resume-education-title"', body)
        self.assertIn('href="https://t.me/rove63"', body)

    def test_every_product_has_four_nonempty_steps(self):
        self.assertEqual(set(PRODUCT_FLOWS), {row[0] for row in PRODUCTS})
        for steps in PRODUCT_FLOWS.values():
            self.assertEqual(len(steps), 4)
            self.assertTrue(all(step.strip() for step in steps))

    def test_decorative_artwork_is_unique_and_has_no_external_resources(self):
        self.assertEqual(set(PRODUCT_VISUALS), {row[0] for row in PRODUCTS})
        glyphs = [glyph for _, glyph in PRODUCT_VISUALS.values()]
        self.assertEqual(len(glyphs), len(set(glyphs)))
        for slug in PRODUCT_VISUALS:
            artwork = product_visual(slug)
            self.assertIn('aria-hidden="true"', artwork)
            self.assertIn('focusable="false"', artwork)
            for forbidden in ('<script', 'href=', 'src=', '<foreignObject', 'onload='):
                self.assertNotIn(forbidden, artwork)

    def test_homepage_showcase_has_a_link_for_every_product(self):
        home = (DOCS / "index.html").read_text(encoding="utf-8")
        for slug, *_ in PRODUCTS:
            self.assertIn(f'href="./products.html#{slug}"', home)

    def test_standalone_navigation_marks_current_page(self):
        for slug, count in (("services", 2), ("products", 2), ("projects", 2),
                            ("about", 2), ("brief", 2), ("contacts", 2), ("resume", 1)):
            page = (DOCS / f"{slug}.html").read_text(encoding="utf-8")
            self.assertEqual(page.split("<main", 1)[0].count(
                f'href="./{slug}.html" aria-current="page"'), count)

    def test_brief_examples_match_product_catalogue(self):
        for path in ("index.html", "brief.html"):
            page = (DOCS / path).read_text(encoding="utf-8")
            selector = page.split('id="brief-example"', 1)[1].split("</select>", 1)[0]
            for slug, name, *_ in PRODUCTS:
                self.assertIn(f'<option value="{slug}">{name}</option>', selector)

    def test_flagship_brief_links_preserve_example_and_format(self):
        home = (DOCS / "index.html").read_text(encoding="utf-8")
        brief_examples = []
        for path in ("index.html", "brief.html"):
            page = (DOCS / path).read_text(encoding="utf-8")
            selector = page.split('id="brief-example"', 1)[1].split("</select>", 1)[0]
            brief_examples.append(selector)
        for card, fmt, example, name in (
                ("meet", "mini-apps", "studmeet", "StudMeet"),
                ("clean", "mini-apps", "chistivo", "Чистиво"),
                ("tender", "web", "tender-hunter", "Tender Hunter")):
            with self.subTest(card=card):
                section = home.split(f'class="flagship-card flagship-{card}"', 1)[1].split("</article>", 1)[0]
                self.assertIn(f'href="./brief.html?format={fmt}&amp;example={example}#project-brief"', section)
                for selector in brief_examples:
                    self.assertIn(f'<option value="{example}">{name}</option>', selector)

    def test_case_pages_match_generator_and_link_back(self):
        self.assertEqual(set(PRODUCT_CASES), {row[0] for row in PRODUCTS})
        for row in PRODUCTS:
            slug, name, _, _, scenario, *_ = row
            html = (DOCS / f"product-{slug}.html").read_text(encoding="utf-8")
            self.assertEqual(html, render_page(f"product-{slug}", name, scenario, product_case(row)))
            self.assertIn(f'href="./products.html#{slug}"', html)
            self.assertIn(f'&amp;example={slug}#project-brief', html)
            self.assertIn(f'href="./product-{slug}.html"', lab())

    def test_product_ids_and_service_links(self):
        ids = [row[0] for row in PRODUCTS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue({"vexlo", "zadly", "support", "chistivo",
                         "tender-hunter", "studhub-editor"}.issubset(ids))
        service_ids = {service.slug for service in SERVICES}
        for row in PRODUCTS:
            self.assertIn(row[-1], service_ids)


if __name__ == "__main__":
    unittest.main()
