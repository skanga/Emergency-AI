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
                                ('R', ('recommended', [])),
                                ('llama', ('select', ['llama'])),
                                ('', ('skip', [])), ('Q', ('skip', [])),
                                ('d', ('details', []))]:
            with self.subTest(value=value):
                self.assertEqual(parse(value, ['app', 'llama']), expected)
        for value in ('0', '3', '-1', '1-2', 'A,1', 'R,1', 'drivers', '1,,2', ',1', '1,'):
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

    def test_recommended_selection_keeps_active_engine_and_cpu_fallback(self):
        from app import upgrade_assets
        report = {'components': [row('app'), row(backend='cpu'), row(backend='cuda'),
                                 row(backend='vulkan'), row('kiwix-data')]}
        output = io.StringIO()
        with patch.object(upgrade_assets, '_model_runtime', return_value=(None, 'cuda')) as active, \
                patch('builtins.input', return_value='R'), contextlib.redirect_stdout(output):
            selected = self.api().choose_components(report, root='/installation')
        self.assertEqual(selected, ['app', 'llama:cpu', 'llama:cuda', 'kiwix-data'])
        active.assert_called_once()
        self.assertIn('recommended', output.getvalue().lower())

    def test_recommended_selection_uses_cpu_when_gpu_is_unavailable(self):
        from app import upgrade_assets
        report = {'components': [row('app'), row(backend='cpu'), row(backend='cuda'),
                                 row(backend='vulkan')]}
        with patch.object(upgrade_assets, '_model_runtime', return_value=(None, 'cpu')), \
                patch('builtins.input', return_value='r'), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(self.api().choose_components(report, root='/installation'),
                             ['app', 'llama:cpu'])

    def test_recommended_selection_without_matching_engine_returns_to_menu(self):
        from app import upgrade_assets
        report = {'components': [row(backend='vulkan')]}
        output = io.StringIO()
        with patch.object(upgrade_assets, '_model_runtime', return_value=(None, 'cuda')), \
                patch('builtins.input', side_effect=['R', 'A']), contextlib.redirect_stdout(output):
            self.assertEqual(self.api().choose_components(report, root='/installation'), ['llama'])
        self.assertIn('No recommended updates', output.getvalue())

    def test_startup_menu_combines_updates_and_actions(self):
        report = {'components': [row('app', size=None), row(backend='cpu', size=23_700_000),
                                 row(backend='cuda', size=677_200_000),
                                 row(backend='vulkan', size=35_900_000),
                                 row('drivers', status='manual')]}
        output = io.StringIO()
        with patch('builtins.input', return_value='') as prompt, contextlib.redirect_stdout(output):
            self.assertEqual(self.api().choose_components(report, startup=True), [])
        text = output.getvalue()
        self.assertIn('[Enter] Start Emergency AI without updating', text)
        self.assertIn('[1] Update Emergency AI application', text)
        self.assertIn('[2] Update FULL AI engine — 736.8 MB (includes CPU, NVIDIA, Vulkan)', text)
        self.assertIn('[R] Update recommended versions only (skip unused AI engines)', text)
        self.assertIn('[A] Update all available', text)
        self.assertIn('[D] Show full update details', text)
        self.assertNotIn('1,2    Update selected items', text)
        self.assertNotIn('Use D for details', text)
        self.assertIn('Starting without updates…', text)
        prompt.assert_called_once_with('Choice (you can combine numbers, such as 1,2) [Enter = start without updating]: ')

    def test_standalone_menu_enter_exits_without_updating(self):
        output = io.StringIO()
        with patch('builtins.input', return_value='') as prompt, contextlib.redirect_stdout(output):
            self.assertEqual(self.api().choose_components({'components': [row()]}), [])
        self.assertIn('[Enter] Exit without updating', output.getvalue())
        self.assertIn('Exiting without updates.', output.getvalue())
        prompt.assert_called_once_with('Choice (you can combine numbers, such as 1,2) [Enter = exit without updating]: ')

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
        self.assertIn('[Enter] Exit without updating', output.getvalue())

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
