"""Pruebas sin Internet ni credenciales."""
import unittest
from monitor import paper_key, select_papers, embed, validate_webhook


def sample(n, doi=None):
    return {"paperId": f"{n:040x}", "title": "Título de prueba", "year": 2026,
            "externalIds": {"DOI": doi} if doi else {}}


class MonitorTests(unittest.TestCase):
    def test_doi_dedup(self):
        a, b = sample(1, "10.0000/ABC"), sample(2, "10.0000/abc")
        self.assertEqual(paper_key(a), paper_key(b))
        self.assertEqual(select_papers([[a, b]], set(), 5), [a])

    def test_seen_and_cap(self):
        a, b, c = sample(1), sample(2), sample(3)
        self.assertEqual(select_papers([[a, b], [c]], {paper_key(a)}, 1), [c])

    def test_embed(self):
        self.assertIn("utm_source=api", embed(sample(1))["url"])
        self.assertIn("Pendiente", embed(sample(1))["fields"][1]["value"])

    def test_webhook(self):
        self.assertTrue(validate_webhook("https://discord.com/api/webhooks/123/abc").endswith("?wait=true"))
        with self.assertRaises(RuntimeError):
            validate_webhook("https://example.org/api/webhooks/123/abc")


if __name__ == "__main__":
    unittest.main()
