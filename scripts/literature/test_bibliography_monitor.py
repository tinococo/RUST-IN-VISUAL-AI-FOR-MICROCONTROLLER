"""Pruebas sin credenciales ni llamadas de red."""
import unittest
from datetime import date
from bibliography_monitor import audit, eligible, recent, rotate, normalized


class BibliographyTests(unittest.TestCase):
    def setUp(self):
        self.seed = {"number": 1, "title": "Tiny Neural Networks", "first_author": "García", "year": 2024,
                     "identifier": "DOI:10.0000/test", "source_url": "https://doi.org/10.0000/test"}
        self.paper = {"paperId": "a" * 40, "title": "Tiny Neural Networks", "year": 2024,
                      "authors": [{"name": "Ana García"}], "externalIds": {"DOI": "10.0000/TEST"}}

    def test_match(self):
        self.assertTrue(audit(self.seed, self.paper)["match"])
        self.assertEqual(audit(self.seed, self.paper)["issues"], [])

    def test_compound_surname(self):
        seed = dict(self.seed, first_author="García-López")
        paper = dict(self.paper, authors=[{"name": "Ana García-López"}])
        self.assertTrue(audit(seed, paper)["match"])

    def test_arxiv_doi_alias(self):
        seed = dict(self.seed, identifier="DOI:10.48550/arXiv.2409.19432",
                    source_url="https://arxiv.org/abs/2409.19432")
        paper = dict(self.paper, externalIds={"ArXiv": "2409.19432"})
        self.assertTrue(audit(seed, paper)["match"])
        self.assertIn("arXiv coincide; DOI no confirmado por Semantic Scholar", audit(seed, paper)["issues"])

    def test_mismatch(self):
        wrong = dict(self.paper, title="Unrelated article", year=2026)
        self.assertFalse(audit(self.seed, wrong)["match"])
        self.assertIn("Año diferente o ausente", audit(self.seed, wrong)["issues"])

    def test_missing(self):
        self.assertFalse(audit(self.seed, None)["match"])

    def test_duplicate(self):
        match = audit(self.seed, self.paper)
        self.assertEqual(len(eligible([match, match])), 1)

    def test_recent(self):
        self.assertFalse(recent({"year": 2026}, date(2026, 1, 1)))
        self.assertTrue(recent({"publicationDate": "2026-02-01"}, date(2026, 1, 1)))

    def test_rotation(self):
        self.assertEqual(len(set(rotate(list(range(10)), date(2026, 11, 29)))), 3)
        self.assertEqual(rotate([], date(2026, 11, 29)), [])


if __name__ == "__main__":
    unittest.main()
