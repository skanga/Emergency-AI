"""Guard against reintroducing unsafe shortcuts in original multilingual guides."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "knowledge"
LANGUAGES = ("en", "pt", "es")


class WaterDiyGuideRefreshTests(unittest.TestCase):
    def test_water_limits_and_region_specific_measurements(self):
        for lang in LANGUAGES:
            with self.subTest(language=lang):
                text = (ROOT / lang / "01-water.md").read_text()
                for required in ("5–9%", "30 minut", "Cryptosporidium",
                                 "about-home-water-treatment-systems.html",
                                 "folder_hipoclorito_de_sodio.pdf"):
                    self.assertIn(required, text)
                self.assertIn("2.5%" if lang == "en" else "2,5%", text)
                self.assertIn("0.1 mL" if lang == "en" else "0,1 mL", text)
                self.assertIn("6,500" if lang == "en" else "6.500", text)
                self.assertIn({"en": "solvents and pesticides can pass",
                               "pt": "solventes e pesticidas podem passar",
                               "es": "disolventes y pesticidas pueden pasar"}[lang], text)
                for unsafe in ("100 mL", "1–2 drops", "1–2 gotas", "0.5–1 L", "0,5–1 L"):
                    self.assertNotIn(unsafe, text)

    def test_no_soap_taste_or_guessed_lye_recipe(self):
        for lang in LANGUAGES:
            with self.subTest(language=lang):
                text = (ROOT / lang / "08-hygiene-sanitation.md").read_text()
                self.assertIn("002487.htm", text)
                self.assertIn({"en": "Never taste soap or lye", "pt": "Nunca prove sabão ou lixívia",
                               "es": "Nunca pruebe jabón o lejía"}[lang], text)
                self.assertIn("60%", text)
                for unsafe in ("2 parts lye", "2 partes de lixívia", "2 partes de lejía",
                               "1–3 horas", "1–3 hours", "2–4 weeks", "2–4 semanas"):
                    self.assertNotIn(unsafe, text)

    def test_alcohol_purity_and_sterilization_boundaries(self):
        for lang in LANGUAGES:
            with self.subTest(language=lang):
                text = (ROOT / lang / "09-alcohol.md").read_text()
                for required in ("chemical-disinfectants.html", "WHO-IER-PSP-2010.5", "60%", "72"):
                    self.assertIn(required, text)
                self.assertIn({"en": "does not establish purity or exclude methanol",
                               "pt": "não comprovam pureza nem excluem metanol",
                               "es": "no demuestran pureza ni excluyen metanol"}[lang], text)
                self.assertIn({"en": "Boiling is not a substitute for validated sterilization",
                               "pt": "Fervura não substitui esterilização validada",
                               "es": "Hervir no sustituye una esterilización validada"}[lang], text)
                for unsafe in ("50 mL", "78 and 92", "78 e 92", "78 y 92", "760 mL", "8,333 mL", "8.333 mL"):
                    self.assertNotIn(unsafe, text)

    def test_review_metadata_and_source_parity(self):
        import re
        for name in ("01-water.md", "08-hygiene-sanitation.md", "09-alcohol.md"):
            urls = []
            for lang in LANGUAGES:
                with self.subTest(language=lang, guide=name):
                    text = (ROOT / lang / name).read_text()
                    urls.append(set(re.findall(r"https://[^\s)]+", text)))
                    self.assertEqual(text.count("2026-11-28"), 1)
            self.assertEqual(urls[0], urls[1], name)
            self.assertEqual(urls[0], urls[2], name)
