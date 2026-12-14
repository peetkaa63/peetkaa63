"""Keep the published Product Lab in sync with its source catalogue."""
import unittest

from build_studio import DOCS, PRODUCTS, PRODUCT_FLOWS, lab
from services import SERVICES


class ProductCatalogueTest(unittest.TestCase):
    def test_published_catalogue_matches_generator(self):
        self.assertIn(lab(), (DOCS / "products.html").read_text(encoding="utf-8"))

    def test_every_product_has_four_nonempty_steps(self):
        self.assertEqual(set(PRODUCT_FLOWS), {row[0] for row in PRODUCTS})
        for steps in PRODUCT_FLOWS.values():
            self.assertEqual(len(steps), 4)
            self.assertTrue(all(step.strip() for step in steps))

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
