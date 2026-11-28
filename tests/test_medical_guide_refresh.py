"""Safety-content regression guards, not clinical validation of the guide."""
from pathlib import Path
import re

import unittest

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ('en', 'pt', 'es')


def guide(language):
    return (ROOT / 'knowledge' / language / '07-first-aid-medicine.md').read_text(encoding='utf-8')


def sections(text):
    return re.split(r'^## .+$', text, flags=re.MULTILINE)[1:]


class MedicalGuideRefreshTests(unittest.TestCase):
    def test_every_section_has_sources_and_review_date(self):
        for language in LANGUAGES:
            with self.subTest(language=language):
                bodies = sections(guide(language))
                self.assertEqual(len(bodies), 16)
                for body in bodies:
                    self.assertRegex(body, r"\]\(https://[^)]+\)")
                    self.assertIn('2026-11-28', body)

    def test_critical_actions_remain_in_every_translation(self):
        translations = (
            ('en', 'heel of one hand', 'two thumbs', 'do not tie or cut', 'taste cannot verify'),
            ('pt', 'base de uma mão', 'dois polegares', 'não amarre nem corte', 'o sabor não verifica'),
            ('es', 'talón de una mano', 'dos pulgares', 'no lo ate ni corte', 'el sabor no verifica'),
        )
        for language, heel, thumbs, cord, taste in translations:
            with self.subTest(language=language):
                text = guide(language)
                bodies = sections(text)
                self.assertIn(heel, bodies[1])
                self.assertIn(thumbs, bodies[1])
                self.assertIn(heel, bodies[2])
                self.assertIn(cord, bodies[14])
                self.assertIn(taste, bodies[8])
                for obsolete in ('two fingers', 'dois dedos', 'dos dedos', '5–15', '6–8 hours', '6–8 horas'):
                    self.assertNotIn(obsolete, text)
                self.assertIn('5 min', bodies[13])
                self.assertIn('15 min', bodies[11])
                self.assertIn('ibuprof', bodies[9])
                self.assertIn('dengue', bodies[9])

    def test_translations_preserve_critical_clinical_numbers(self):
        # Exclude source labels, which may contain translated dates or editions.
        for index in (1, 2, 3, 5, 6, 8, 9, 11, 13, 14):
            with self.subTest(section=index):
                values = []
                for language in LANGUAGES:
                    body = sections(guide(language))[index].split('\n> ')[0]
                    body = re.sub(r'^\d+\. ', '', body, flags=re.MULTILINE)
                    values.append(re.findall(r'\d+(?:[.,]\d+)?', body.replace(',', '.')))
                self.assertEqual(values[0], values[1])
                self.assertEqual(values[0], values[2])
