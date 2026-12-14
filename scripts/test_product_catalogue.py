"""Keep the published Product Lab in sync with its source catalogue."""
import unittest

from build_studio import DOCS, PRODUCTS, PRODUCT_FLOWS, PRODUCT_VISUALS, lab, product_visual
from services import SERVICES


class ProductCatalogueTest(unittest.TestCase):
    def test_published_catalogue_matches_generator(self):
        self.assertIn(lab(), (DOCS / "products.html").read_text(encoding="utf-8"))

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
