"""Selection and preview contracts, without providers or installed assets."""
import contextlib
import copy
import io
import unittest
from unittest.mock import patch


def row(component='llama', status='available', backend='cpu', size=100):
    return {'component': component, 'status': status,
            'installed': {'tag': 'b1', 'backend': backend, 'platform': 'linux-x86_64', 'path': 'runtime/' + backend},
            'candidate': {'identity': 'b2', 'size': size}, 'reason': 'provider reason'}


class UpgradeMenuTests(unittest.TestCase):
    def api(self):
        from app import upgrade_menu
        return upgrade_menu

    def test_parser_accepts_actions_numbers_and_legacy_names(self):
        parse = self.api().parse_choice
        for value, expected in [('2,1,2', ('select', ['app', 'llama'])),
                                ('2 1', ('select', ['app', 'llama'])),
                                (' A ', ('select', ['app', 'llama'])),
                                ('all', ('select', ['app', 'llama'])),
                                ('llama', ('select', ['llama'])),
                                ('', ('skip', [])), ('Q', ('skip', [])),
                                ('d', ('details', []))]:
            with self.subTest(value=value):
                self.assertEqual(parse(value, ['app', 'llama']), expected)
        for value in ('0', '3', '-1', '1-2', 'A,1', 'drivers', '1,,2', ',1', '1,'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse(value, ['app', 'llama'])

    def test_groups_only_available_stable_and_no_mutation(self):
        report = {'components': [row('kiwix-data'), row('kiwix-data'), row(backend='cuda'), row('app'), row(),
                                 row(backend='vulkan'), row(status='manual'), row('model', 'current')]}
        before = copy.deepcopy(report)
        groups = self.api().groups(report)
        self.assertEqual([name for name, _ in groups], ['app', 'llama', 'kiwix-data'])
        self.assertEqual(len(groups[1][1]), 3)
        self.assertEqual(len(groups[2][1]), 2)
        self.assertEqual(report, before)
        self.assertEqual(self.api().groups({'components': []}), [])

    def test_size_includes_cuda_companion_and_unknown_artifacts(self):
        rows = [row(size=100), row(size=None), row(size=0), row(size='20'), row(size=True)]
        rows[0]['candidate']['runtime_asset'] = {'size': 250}
        self.assertEqual(self.api().download_size(rows), (350, 4))

    def test_details_invalid_retry_keeps_selection(self):
        report = {'components': [row('app'), row(), row('drivers', 'manual')]}
        output = io.StringIO()
        with patch('builtins.input', side_effect=['D', '99', '2']), contextlib.redirect_stdout(output):
            self.assertEqual(self.api().choose_components(report), ['llama'])
        self.assertIn('provider reason', output.getvalue())
        self.assertIn('Invalid selection', output.getvalue())
        self.assertIn('Exit without updates', output.getvalue())

    def test_skip_eof_and_no_available_never_require_a_selection(self):
        for answer in ('', 'quit', EOFError()):
            with self.subTest(answer=answer), patch('builtins.input', side_effect=[answer]), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(self.api().choose_components({'components': [row()]}, startup=True), [])
        output = io.StringIO()
        with patch('builtins.input') as prompt, contextlib.redirect_stdout(output):
            self.assertEqual(self.api().choose_components({'components': [row(status='unavailable')]}), [])
        prompt.assert_not_called()
        self.assertIn('unavailable', output.getvalue())
        self.assertIn('--check-updates', output.getvalue())

    def test_preview_names_variants_and_deferred_rows(self):
        rows = [row('app', size=None)] + [row(backend=b) for b in ('cpu', 'cuda', 'vulkan')]
        skipped = [row('kiwix-data', 'unknown')]
        skipped[0]['installed']['path'] = 'zim/custom.zim'
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.api().show_preview(rows, skipped)
        for value in ('CPU version', 'NVIDIA version', 'Vulkan', 'custom.zim', 'not been verified', 'saved so you can undo', 'at least'):
            self.assertIn(value, output.getvalue())


    def test_known_nonselectable_name_explains_status_before_retry(self):
        report = {'components': [row('app'), row('python', 'manual')]}
        report['components'][1]['reason'] = 'Use a separate system interpreter'
        output = io.StringIO()
        with patch('builtins.input', side_effect=['python', '1']), contextlib.redirect_stdout(output):
            self.assertEqual(self.api().choose_components(report), ['app'])
        self.assertIn('manual', output.getvalue())
        self.assertIn('Use a separate system interpreter', output.getvalue())
