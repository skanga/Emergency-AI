"""Guard against reintroducing the original unsafe preservation shortcuts.

These text checks do not validate recipes or replace food-safety review.
"""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class FoodPreservationRegressionTests(unittest.TestCase):
    def test_unsafe_shortcuts_are_absent_in_each_translation(self):
        old_shortcuts = {
            "en": ["in the sun (covered with mesh", "stacked for 12–24 h", "Cold smoke (below 30", "Mold on the surface: remove", "lasts weeks in a cool place", "last months.", "oxygen-free"],
            "pt": ["ao sol (cobertas com tela", "empilhada por 12–24 h", "Fumaça fria (abaixo de 30", "Mofo na superfície: retire", "dura semanas em local fresco", "duram meses.", "sem oxigênio"],
            "es": ["al sol (cubiertas con malla", "apilada durante 12–24 h", "Humo frío (menos de 30", "Moho en la superficie: retírelo", "dura semanas en un lugar fresco", "duran meses.", "sin oxígeno"],
        }
        for language, phrases in old_shortcuts.items():
            text = (ROOT / "knowledge" / language / "04-food.md").read_text()
            for phrase in phrases:
                with self.subTest(language=language, shortcut=phrase):
                    self.assertNotIn(phrase, text)

    def test_each_translation_has_complete_recipe_sources_and_heat_limits(self):
        for language in ("en", "pt", "es"):
            text = (ROOT / "knowledge" / language / "04-food.md").read_text()
            with self.subTest(language=language):
                for path in ("/how/dry/recipes/jerky/", "/how/ferment/recipes/sauerkraut/", "/botulism/prevention/home-canned-foods.html"):
                    self.assertIn(path, text)
                # Pre-drying meat/poultry temperatures, with decimal localization.
                for temperature in (r"71[.,]1\s*°C", r"73[.,]9\s*°C", r"60\s*°C"):
                    self.assertRegex(text, temperature)
                self.assertIn("2026-11-28", text)

    def test_adjacent_storage_and_preparation_shortcuts_are_removed(self):
        unsafe = {
            "en": ["it finishes cooking on its own", "it lasts indefinitely", "treat it as bitter", "must be boiled for hours"],
            "pt": ["termina de cozinhar sozinha", "dura indefinidamente", "trate como brava", "deve ser fervido por horas"],
            "es": ["termina de cocinarse sola", "dura indefinidamente", "trátela como amarga", "debe hervirse durante horas"],
        }
        for language, phrases in unsafe.items():
            text = (ROOT / "knowledge" / language / "04-food.md").read_text().lower()
            with self.subTest(language=language):
                self.assertTrue(all(phrase not in text for phrase in phrases))
                self.assertIn("−18 °c", text)
                self.assertIn("/consumer/prevention-of-foodborne-illness/cassava", text)

    def test_canning_discard_warning_is_preserved(self):
        warnings = {"en": "discard it without tasting it", "pt": "descarte sem provar", "es": "deséchela sin probarla"}
        for language, warning in warnings.items():
            with self.subTest(language=language):
                self.assertIn(warning, (ROOT / "knowledge" / language / "04-food.md").read_text())
