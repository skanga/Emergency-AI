"""Prevent reintroducing hazardous cross-chapter shortcuts."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]/'knowledge'


class CrossGuideSafetyTests(unittest.TestCase):
    def test_no_ventilation_exception_for_camping_stoves(self):
        for lang,phrase in [('en','closed room without ventilation'),('pt','cômodo fechado sem ventilação'),('es','habitación cerrada sin ventilación')]:
            with self.subTest(lang=lang):self.assertNotIn(phrase,(ROOT/lang/'03-shelter.md').read_text())

    def test_no_wall_outlet_backfeed_exception(self):
        for lang,phrase in [('en','household outlet without a transfer switch'),('pt','tomada da casa sem chave de transferência'),('es','enchufe de la casa sin un interruptor de transferencia')]:
            with self.subTest(lang=lang):self.assertNotIn(phrase,(ROOT/lang/'10-energy-light.md').read_text())

    def test_no_taste_test_last_resort(self):
        for lang,phrase in [('en','should be a **last resort**'),('pt','deve ser **último recurso**'),('es','debe ser el **último recurso**')]:
            with self.subTest(lang=lang):self.assertNotIn(phrase,(ROOT/lang/'06-foraging-hunting-fishing.md').read_text())

    def test_no_toxic_smoke_signal_recipe(self):
        for lang,phrase in [('en','dark smoke (rubber, oil)'),('pt','fumaça escura (borracha, óleo)'),('es','humo oscuro (caucho, aceite)')]:
            with self.subTest(lang=lang):self.assertNotIn(phrase,(ROOT/lang/'11-communication-navigation.md').read_text())

    def test_usb_regulator_warning_is_at_the_connection_instruction(self):
        for lang, heading, regulated, obsolete in [
            ('en', '## Simple solar system', 'regulated USB charger', 'for USB and 12 V LEDs, connect directly'),
            ('pt', '## Sistema solar simples', 'carregador USB regulado', 'para USB e LED 12 V, use diretamente'),
            ('es', '## Sistema solar simple', 'cargador USB regulado', 'para USB y LED de 12 V, use la corriente directamente'),
        ]:
            with self.subTest(lang=lang):
                text=(ROOT/lang/'10-energy-light.md').read_text()
                section=text.split(heading,1)[1].split('\n## ',1)[0]
                self.assertIn(regulated,section)
                self.assertNotIn(obsolete,text)

    def test_knot_tables_do_not_advertise_rescue_uses(self):
        for lang, obsolete in [('en', ('secure loop (climbing)', 'stretchers')),
                               ('pt', ('alça segura (escalada)', 'macas')),
                               ('es', ('lazo seguro (escalada)', 'camillas'))]:
            with self.subTest(lang=lang):
                text=(ROOT/lang/'12-tools-knots-repairs.md').read_text()
                for phrase in obsolete:
                    self.assertNotIn(phrase,text)
