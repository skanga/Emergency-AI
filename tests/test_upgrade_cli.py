import contextlib
import importlib.util
import io
import json
import os
import shlex
from pathlib import Path
import tempfile
import unittest
import subprocess
import sys
from unittest.mock import patch


class UpgradeCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def api(self):
        self.assertIsNotNone(importlib.util.find_spec('app.upgrade_cli'), 'upgrade CLI not implemented')
        from app import upgrade_cli
        return upgrade_cli

    def report(self, status='available'):
        return {'checked_at': '2026-11-25T00:00:00+00:00', 'components': [
            {'component': 'app', 'status': status, 'installed': {'commit': 'a'*40},
             'candidate': {'commit': 'b'*40, 'identity': 'b'*40}, 'reason': 'test'}]}

    def test_migration_plan_and_apply_dispatch_without_update_discovery(self):
        api = self.api()
        from app import upgrade_migration
        with patch.object(upgrade_migration, 'run', return_value=0) as run, patch.object(api, 'check') as check:
            self.assertEqual(api.main(['--plan-migration','--commit','a'*40,'--output',str(self.root.parent/'plan.json')],root=self.root),0)
            self.assertEqual(run.call_args.args[1].command,'plan-migration')
            self.assertEqual(api.main(['--apply-migration',str(self.root.parent/'plan.json'),'--yes'],root=self.root),0)
            self.assertEqual(run.call_args.args[1].command,'apply-migration')
            check.assert_not_called()

    def test_json_check_does_not_apply(self):
        api = self.api()
        out = io.StringIO()
        with patch.object(api, 'check', return_value=self.report()), patch.object(api, 'apply_record') as apply, contextlib.redirect_stdout(out):
            self.assertEqual(api.main(['--check-updates', '--json'], root=self.root), 0)
        self.assertEqual(json.loads(out.getvalue())['components'][0]['status'], 'available')
        apply.assert_not_called()

    def test_report_identifies_backend_and_installed_python_asset(self):
        api = self.api()
        report = {'checked_at': 'now', 'components': [
            {'component': 'llama', 'status': 'available', 'installed': {'tag': 'b1', 'backend': 'cuda', 'platform': 'linux-x86_64'}, 'candidate': {'identity': 'b2'}, 'reason': 'test'},
            {'component': 'python', 'status': 'manual', 'installed': {'asset': 'cpython-3.12.16+20261110.tar.gz'}, 'candidate': None, 'reason': 'test'}]}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            api.show(report)
        self.assertIn('llama [linux-x86_64/cuda]', out.getvalue())
        self.assertIn('cpython-3.12.16+20261110.tar.gz', out.getvalue())

    def test_noninteractive_requires_explicit_selection_and_yes(self):
        api = self.api()
        with patch('sys.stdin.isatty', return_value=False), patch.object(api, 'check', return_value=self.report()), patch.object(api, 'apply_record') as apply, contextlib.redirect_stdout(io.StringIO()):
            self.assertNotEqual(api.main(['--upgrade', '--yes'], root=self.root), 0)
            self.assertNotEqual(api.main(['--upgrade', '--component', 'app'], root=self.root), 0)
            apply.assert_not_called()

    def test_selected_component_is_only_one_applied(self):
        api = self.api()
        result = self.report()
        result['components'].append(dict(result['components'][0], component='model'))
        with patch.object(api, 'check', return_value=result), patch.object(api, 'apply_record', return_value='test-transaction') as apply, patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(api.main(['upgrade', '--component', 'app', '--yes'], root=self.root), 0)
        self.assertEqual(apply.call_count, 1)
        self.assertEqual(apply.call_args.args[1]['component'], 'app')

    def test_upgrade_prints_native_retained_recovery_command_with_explicit_root(self):
        api = self.api()
        root = self.root / 'old kit'
        root.mkdir()
        out = io.StringIO()
        with patch.object(api, 'apply_record', return_value='test-transaction'), patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(out):
            api.perform(root, self.report(), ['app'], yes=True)
        args = [sys.executable, str(root.resolve() / 'runtime/upgrades/test-transaction/recover.py'),
                '--root', str(root.resolve()), '--rollback', 'test-transaction']
        command = subprocess.list2cmdline(args) if os.name == 'nt' else shlex.join(args)
        self.assertIn('Rollback: ' + command, next((root/'runtime/upgrade-logs').glob('*.log')).read_text())
        self.assertNotIn(command, out.getvalue())

    def test_upgrade_scopes_discovery_to_selected_component(self):
        api=self.api()
        report=self.report('current')
        report['components'][0]['component']='llama'
        with patch.object(api,'check',return_value=report) as check, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(api.main(['upgrade','--component','llama','--yes'],root=self.root),0)
        self.assertEqual(check.call_args.kwargs.get('components'),['llama'])

    def test_default_decline_and_offline_start_continue(self):
        api = self.api()
        with patch('sys.stdin.isatty', return_value=True), patch('builtins.input', return_value=''), patch.object(api, 'check', return_value=self.report()), patch.object(api, 'apply_record') as apply, contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(api.startup(self.root, {}))
            apply.assert_not_called()
        with patch('sys.stdin.isatty', return_value=True), patch.object(api, 'check', side_effect=OSError('offline')), contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(api.startup(self.root, {}))

    def test_noninteractive_and_optout_start_do_no_network(self):
        api = self.api()
        with patch('sys.stdin.isatty', return_value=False), patch.object(api, 'check') as check:
            self.assertFalse(api.startup(self.root, {}))
        check.assert_not_called()
        with patch('sys.stdin.isatty', return_value=True), patch.object(api, 'check') as check:
            self.assertFalse(api.startup(self.root, {'check_updates_on_start': False}))
        check.assert_not_called()

    def test_recent_cache_skips_network_but_explicit_check_does_not(self):
        api = self.api()
        with patch('sys.stdin.isatty', return_value=True), patch('builtins.input', return_value=''), patch.object(api, 'check', return_value=self.report()) as check, contextlib.redirect_stdout(io.StringIO()):
            api.startup(self.root, {})
            api.startup(self.root, {})
            self.assertEqual(check.call_count, 1)
            api.main(['--check-updates'], root=self.root)
            self.assertEqual(check.call_count, 2)

    def test_emergency_cli_accepts_upgrade_alias_and_help(self):
        result = subprocess.run([sys.executable, 'emergency.py', '--upgrade', '--help'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--component', result.stdout)

    def test_start_parser_accepts_offline_override(self):
        import emergency
        with patch.object(sys, 'argv', ['emergency.py', '--no-update-check']), patch.object(emergency, 'cmd_start', return_value=0) as start:
            self.assertEqual(emergency.main(), 0)
        self.assertTrue(start.call_args.args[0].no_update_check)

    def test_adopt_alias_verifies_existing_assets_without_update_check(self):
        api = self.api()
        from app import upgrade_inventory
        result = {'transaction_id': 'abc', 'adopted': [{'component': 'model', 'path': 'models/test.gguf'}], 'unknown': []}
        with patch.object(upgrade_inventory, 'adopt', return_value=result) as adopt, patch.object(api, 'check') as check, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(api.main(['--adopt', '--component', 'model'], root=self.root), 0)
        adopt.assert_called_once()
        check.assert_not_called()

    def test_external_updater_checks_explicit_target_without_overlay(self):
        api = self.api()
        target = self.root / 'old kit'
        target.mkdir()
        with patch.object(api, 'check', return_value=self.report()) as check, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(api.main(['--check-updates', '--root', str(target)], root=self.root), 0)
        self.assertEqual(check.call_args.args[0], target.resolve())

    def test_custom_archive_does_not_block_available_managed_archive(self):
        api = self.api()
        report = self.report()
        report['components'][0]['component'] = 'kiwix-data'
        report['components'].append({'component': 'kiwix-data', 'status': 'unknown', 'candidate': None, 'reason': 'custom', 'installed': {'path': 'zim/custom.zim'}})
        with patch.object(api, 'check', return_value=report), patch.object(api, 'apply_record', return_value='id') as apply, patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(api.main(['upgrade', '--component', 'kiwix-data', '--yes'], root=self.root), 0)
        self.assertEqual(apply.call_count, 1)


class UpgradeSelectionTests(unittest.TestCase):
    setUp = UpgradeCliTests.setUp
    api = UpgradeCliTests.api
    report = UpgradeCliTests.report
    def mixed_report(self):
        from tests.test_upgrade_menu import row
        report = self.report()
        report['components'] += [row(backend=b) for b in ('cpu', 'cuda', 'vulkan')]
        report['components'] += [row('drivers', 'manual'), row('model', 'current'), row('kiwix-data', 'unknown')]
        return report

    def test_all_noninteractive_only_available_app_last(self):
        api = self.api()
        with patch.object(api, 'check', return_value=self.mixed_report()) as check, patch.object(api, 'apply_record', return_value='id') as apply, patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(api.main(['--upgrade', '--all', '--yes'], root=self.root), 0)
        self.assertEqual([c.args[1]['component'] for c in apply.call_args_list], ['llama', 'llama', 'llama', 'app'])
        check.assert_called_once_with(self.root, timeout=30, components=None)

    def test_all_without_available_is_truthful_noop_without_prompt(self):
        api = self.api()
        from tests.test_upgrade_menu import row
        report = {'components': [row('model', 'current'), row('python', 'manual'), row('drivers', 'unavailable')]}
        output = io.StringIO()
        with patch.object(api, 'check', return_value=report), patch.object(api, 'apply_record') as apply, patch('builtins.input') as prompt, contextlib.redirect_stdout(output):
            self.assertEqual(api.main(['upgrade', '--all', '--yes'], root=self.root), 0)
        apply.assert_not_called()
        prompt.assert_not_called()
        self.assertEqual(output.getvalue().count('item is up to date'), 1)
        self.assertIn('2 items need a separate check', output.getvalue())
        details = next((self.root/'runtime/upgrade-logs').glob('*.log')).read_text()
        self.assertIn('manual', details)
        self.assertIn('unavailable', details)

    def test_invalid_automation_rejected_before_discovery(self):
        api = self.api()
        for argv in (['--all'], ['--yes'], ['--component', 'app'], ['--all', '--baseline', 'a'*40]):
            with self.subTest(argv=argv), patch('sys.stdin.isatty', return_value=False), patch.object(api, 'check') as check, contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(api.main(['upgrade', *argv], root=self.root), 1)
                check.assert_not_called()
        with patch.object(api, 'check') as check, contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            api.main(['upgrade', '--all', '--component', 'app'], root=self.root)
        check.assert_not_called()

    def test_menu_details_invalid_and_selection_use_one_check_and_confirmation(self):
        api = self.api()
        with patch('sys.stdin.isatty', return_value=True), patch('builtins.input', side_effect=['D', '99', '2', 'y']) as prompt, patch.object(api, 'check', return_value=self.mixed_report()) as check, patch.object(api, 'apply_record', return_value='id') as apply, patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(api.main(['upgrade'], root=self.root), 0)
        self.assertEqual(prompt.call_count, 4)
        check.assert_called_once()
        self.assertEqual([c.args[1]['component'] for c in apply.call_args_list], ['llama']*3)

    def test_startup_all_numbers_and_legacy_selection(self):
        api = self.api()
        for choice in ('A', '1,2', 'app,llama'):
            with self.subTest(choice=choice), tempfile.TemporaryDirectory() as root, patch('sys.stdin.isatty', return_value=True), patch('builtins.input', side_effect=[choice, 'y']) as prompt, patch.object(api, 'check', return_value=self.mixed_report()) as check, patch.object(api, 'apply_record', return_value='id') as apply, patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(io.StringIO()):
                self.assertTrue(api.startup(Path(root), {}))
                self.assertEqual([c.args[1]['component'] for c in apply.call_args_list], ['llama']*3 + ['app'])
                self.assertEqual(prompt.call_count, 2)
                check.assert_called_once_with(Path(root), timeout=5)

    def test_startup_recommended_selection_skips_unused_engine(self):
        api = self.api()
        from app import upgrade_assets
        with tempfile.TemporaryDirectory() as root, patch('sys.stdin.isatty', return_value=True), \
                patch('builtins.input', side_effect=['R', 'y']), \
                patch.object(upgrade_assets, '_model_runtime', return_value=(None, 'cuda')), \
                patch.object(api, 'check', return_value=self.mixed_report()), \
                patch.object(api, 'apply_record', return_value='id') as apply, \
                patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(api.startup(Path(root), {}))
        self.assertEqual([(call.args[1]['component'], call.args[1]['installed'].get('backend'))
                          for call in apply.call_args_list],
                         [('llama', 'cpu'), ('llama', 'cuda'), ('app', None)])

    def test_decline_and_eof_never_apply(self):
        api = self.api()
        for inputs in ([''], [EOFError()], ['A', 'n'], ['A', EOFError()]):
            with self.subTest(inputs=inputs), patch('sys.stdin.isatty', return_value=True), patch('builtins.input', side_effect=inputs), patch.object(api, 'check', return_value=self.mixed_report()), patch.object(api, 'apply_record') as apply, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(api.main(['upgrade'], root=self.root), 0)
                apply.assert_not_called()

    def test_python_preflight_prevents_every_apply_when_interpreter_is_inside(self):
        api = self.api()
        from tests.test_upgrade_menu import row
        result = {'components': [row('model'), row('python'), self.report()['components'][0]]}
        result['components'][1]['installed']['path'] = 'runtime/python'
        with patch.object(sys, 'executable', str(self.root / 'runtime/python/bin/python')), patch.object(api, 'apply_record') as apply, contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'separate system Python'):
            api.perform(self.root, result, ['model', 'python', 'app'], yes=True)
        apply.assert_not_called()

    def test_external_python_runs_before_app_and_after_assets(self):
        api = self.api()
        from tests.test_upgrade_menu import row
        result = {'components': [self.report()['components'][0], row('python'), row('model')]}
        result['components'][1]['installed']['path'] = 'runtime/python'
        with patch.object(api, 'apply_record', return_value='id') as apply, patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(api.perform(self.root, result, ['model', 'python', 'app'], yes=True))
        self.assertEqual([c.args[1]['component'] for c in apply.call_args_list], ['model', 'python', 'app'])

    def test_partial_failure_reports_completed_failed_and_not_attempted(self):
        api = self.api()
        output = io.StringIO()
        with patch.object(api, 'check', return_value=self.mixed_report()), patch.object(api, 'apply_record', side_effect=['first', ValueError('verification failed')]) as apply, patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(api.main(['upgrade', '--all', '--yes'], root=self.root), 1)
        self.assertEqual(apply.call_count, 2)
        for text in ('Completed: AI engine — CPU version', 'Could not update: AI engine — NVIDIA version', 'Not attempted: AI engine — Vulkan version', 'Not attempted: Emergency AI application', '--undo'):
            self.assertIn(text, output.getvalue())

    def test_current_peer_is_disclosed_in_selected_preview(self):
        api = self.api()
        from tests.test_upgrade_menu import row
        report = {'components': [row(backend='cpu'), row(status='current', backend='cuda')]}
        output = io.StringIO()
        with patch.object(api, 'apply_record', return_value='id') as apply, patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(output):
            self.assertTrue(api.perform(self.root, report, ['llama'], yes=True))
        self.assertEqual(apply.call_count, 1)
        self.assertIn('Keeping AI engine — NVIDIA version', output.getvalue())
        self.assertIn('up to date', output.getvalue())

    def test_current_and_unknown_selection_reports_unknown_without_apply(self):
        api = self.api()
        from tests.test_upgrade_menu import row
        report = {'components': [row('kiwix-data', 'current'), row('kiwix-data', 'unknown')]}
        report['components'][1]['installed']['path'] = 'zim/custom.zim'
        output = io.StringIO()
        with patch.object(api, 'apply_record') as apply, contextlib.redirect_stdout(output):
            self.assertFalse(api.perform(self.root, report, ['kiwix-data'], yes=True))
        apply.assert_not_called()
        self.assertIn('custom.zim', output.getvalue())
        self.assertIn('not been verified', output.getvalue())
        self.assertNotIn('Selected components are current', output.getvalue())

    def test_pending_blocks_apply_and_clean_startup_failure_can_continue(self):
        api = self.api()
        with patch.object(api, 'pending', return_value=['pending-id']), patch.object(api, 'apply_record') as apply, contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'recovery'):
            api.perform(self.root, self.mixed_report(), ['app', 'llama'], yes=True)
        apply.assert_not_called()
        for is_pending in (False, True):
            with self.subTest(pending=is_pending), tempfile.TemporaryDirectory() as root, patch('sys.stdin.isatty', return_value=True), patch('builtins.input', side_effect=['A', 'y']), patch.object(api, 'check', return_value=self.mixed_report()), patch.object(api, 'apply_record', side_effect=ValueError('failed')), patch.object(api, 'pending', side_effect=[[], ['id'] if is_pending else []]), patch.object(api, 'ensure_stopped'), contextlib.redirect_stdout(io.StringIO()):
                # The initial pending check is followed by the startup recovery check after failure.
                if is_pending:
                    with self.assertRaisesRegex(RuntimeError, 'recovery'):
                        api.startup(Path(root), {})
                else:
                    self.assertFalse(api.startup(Path(root), {}))


if __name__ == '__main__':
    unittest.main()
