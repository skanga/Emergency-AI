"""Readable upgrade sizing and explicit confirmation defaults."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import upgrade_cli, upgrade_menu
from tests.test_upgrade_menu import row


class UpdateConfirmationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def run_upgrade(self, answers):
        output = io.StringIO()
        report = {'components': [row('app', size=None)]}
        with patch('sys.stdin.isatty', return_value=True), patch('builtins.input', side_effect=answers) as prompt, patch.object(upgrade_cli, 'check', return_value=report) as check, patch.object(upgrade_cli, 'apply_record', return_value='id') as apply, patch.object(upgrade_cli, 'ensure_stopped'), contextlib.redirect_stdout(output):
            result = upgrade_cli.main(['--upgrade', '--component', 'app'], root=self.root)
        return result, prompt, check, apply, output.getvalue()

    def test_enter_approves_selected_update(self):
        result, prompt, check, apply, _ = self.run_upgrade([''])
        self.assertEqual(result, 0)
        apply.assert_called_once()
        prompt.assert_called_once_with('Update now? [Y/n/d for details] ')
        check.assert_called_once()

    def test_details_and_invalid_input_reprompt_without_rechecking(self):
        result, prompt, check, apply, output = self.run_upgrade(['d', 'maybe', ''])
        self.assertEqual(result, 0)
        self.assertEqual(prompt.call_count, 3)
        check.assert_called_once()
        apply.assert_called_once()
        self.assertIn('provider reason', output)
        self.assertIn('Enter', output)

    def test_no_eof_and_interrupt_never_approve(self):
        for answer in ('n', 'NO', EOFError(), KeyboardInterrupt()):
            with self.subTest(answer=answer):
                result, _, _, apply, _ = self.run_upgrade([answer])
                apply.assert_not_called()
                self.assertEqual(result, 1 if isinstance(answer, KeyboardInterrupt) else 0)

    def test_unknown_application_size_is_explained_once(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            upgrade_menu.show_preview([row('app', size=None)], [])
        text = output.getvalue()
        self.assertIn('  • Emergency AI application\n', text)
        self.assertEqual(text.count("Download size isn’t available yet."), 1)
        self.assertNotIn('download size unknown', text)
        self.assertNotIn('Extra space', text)
        self.assertIn('Your current version will be saved so you can undo the update.', text)

    def test_mixed_sizes_name_unavailable_application_size(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            upgrade_menu.show_preview([row('app', size=None), row(size=737_000_000)], [])
        text = output.getvalue()
        self.assertIn('Download: at least 737.0 MB.', text)
        self.assertIn('application’s download size isn’t available yet', text)
        self.assertNotIn('download size unknown', text)
        self.assertIn('Your current versions will be saved so you can undo the update.', text)

    def test_unknown_companion_is_still_counted_in_minimum(self):
        item = row(size=100_000_000)
        item['candidate']['runtime_asset'] = {'size': None}
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            upgrade_menu.show_preview([item], [])
        text = output.getvalue()
        self.assertIn('Download: at least 100.0 MB.', text)
        self.assertIn('Some download sizes aren’t available yet.', text)
        self.assertNotIn('application’s', text)

    def test_compact_menu_uses_plain_unknown_size_wording(self):
        output = io.StringIO()
        with patch('builtins.input', return_value=''), contextlib.redirect_stdout(output):
            self.assertEqual(upgrade_menu.choose_components({'components': [row('app', size=None)]}), [])
        self.assertIn('download size isn’t available yet', output.getvalue())
        self.assertNotIn('1 download size unknown', output.getvalue())
