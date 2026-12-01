"""Friendly output, durable diagnostics and unattended engine checks."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from app import upgrade_cli, upgrade_menu, upgrade_assets
from tests.test_upgrade_menu import row


class UpgradeOutputTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_default_preview_is_plain_language(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            upgrade_menu.show_preview([row(backend='cpu'), row(backend='cuda')], [])
        self.assertIn('AI engine', out.getvalue())
        self.assertIn('CPU version', out.getvalue())
        self.assertNotIn('linux-x86_64', out.getvalue())
        self.assertNotIn('provider reason', out.getvalue())
        self.assertNotIn('atomic', out.getvalue())

    def test_operation_captures_python_and_child_output_and_keeps_progress(self):
        from app.upgrade_output import UpgradeLog, run_logged, progress
        out = io.StringIO()
        with contextlib.redirect_stdout(out), UpgradeLog(self.root) as log:
            with log.capture():
                print('technical python diagnostic')
                run_logged([sys.executable, '-c', 'import sys; print("child stdout"); print("child stderr", file=sys.stderr)'], check=True)
                progress('Checking download…')
            path = log.path
        self.assertIn('Checking download', out.getvalue())
        self.assertNotIn('technical python', out.getvalue())
        self.assertNotIn('child stdout', out.getvalue())
        text = path.read_text()
        for diagnostic in ('technical python diagnostic', 'child stdout', 'child stderr'):
            self.assertIn(diagnostic, text)

    def test_perform_success_logs_report_recovery_and_subprocess_noise(self):
        from app.upgrade_output import run_logged
        out = io.StringIO()
        def apply(*args):
            print('private technical output')
            run_logged([sys.executable, '-c', 'print("llama banner")'], check=True)
            return 'test-id'
        report = {'components': [row()]}
        with contextlib.redirect_stdout(out), patch.object(upgrade_cli, 'apply_record', side_effect=apply), patch.object(upgrade_cli, 'ensure_stopped'):
            self.assertTrue(upgrade_cli.perform(self.root, report, ['llama'], yes=True))
        text = out.getvalue()
        self.assertIn('Update complete', text)
        self.assertIn('[1/1]', text)
        self.assertNotIn('private technical output', text)
        self.assertNotIn('llama banner', text)
        logs = list((self.root/'runtime/upgrade-logs').glob('*.log'))
        self.assertEqual(len(logs), 1)
        technical = logs[0].read_text()
        for expected in ('provider reason', 'test-id', 'private technical output', 'llama banner', '--rollback'):
            self.assertIn(expected, technical)

    def test_smoke_check_is_noninteractive_and_bounded(self):
        model = self.root/'test.gguf'; model.write_bytes(b'GGUFtest')
        binary = self.root/('llama-cli.exe' if os.name == 'nt' else 'llama-cli'); binary.write_text('fake')
        with patch.object(upgrade_assets.subprocess, 'run') as run:
            upgrade_assets.verify_model(self.root, model, runtime=self.root)
        command = run.call_args.args[0]
        self.assertIn('--single-turn', command)
        self.assertIn('--simple-io', command)
        self.assertEqual(run.call_args.kwargs['stdin'], subprocess.DEVNULL)
        self.assertLessEqual(run.call_args.kwargs['timeout'], 120)

    def test_failure_details_only_in_log_and_success_not_claimed(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(upgrade_cli, 'apply_record', side_effect=ValueError('secret technical diagnostic')), patch.object(upgrade_cli, 'ensure_stopped'):
            with self.assertRaises(ValueError) as failure:
                upgrade_cli.perform(self.root, {'components':[row()]}, ['llama'], yes=True)
        self.assertNotIn('secret technical diagnostic', out.getvalue())
        self.assertNotIn('secret technical diagnostic', str(failure.exception))
        self.assertNotIn('Update complete', out.getvalue())
        self.assertIn('secret technical diagnostic', next((self.root/'runtime/upgrade-logs').glob('*.log')).read_text())

    def test_verbose_keeps_diagnostics_in_both_console_and_log(self):
        from app.upgrade_output import UpgradeLog
        out = io.StringIO()
        with contextlib.redirect_stdout(out), UpgradeLog(self.root, verbose=True) as log:
            with log.capture():
                print('detailed diagnostic')
        self.assertIn('detailed diagnostic', out.getvalue())
        self.assertIn('detailed diagnostic', log.path.read_text())

    def test_real_probe_timeout_preserves_diagnostics_and_stops_child(self):
        from app.upgrade_output import UpgradeLog, run_logged
        pidfile = self.root/'pid.txt'
        script = 'import os,sys,time; open(sys.argv[1],"w").write(str(os.getpid())); print("probe diagnostic",flush=True); time.sleep(30)'
        with contextlib.redirect_stdout(io.StringIO()), UpgradeLog(self.root) as log:
            with self.assertRaises(subprocess.TimeoutExpired):
                run_logged([sys.executable, '-c', script, str(pidfile)], timeout=1, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertIn('probe diagnostic', log.path.read_text())
        if os.name != 'nt':
            with self.assertRaises(ProcessLookupError):
                os.kill(int(pidfile.read_text()), 0)

    def test_details_at_confirmation_do_not_refetch_or_consent(self):
        report = {'components':[row(), row('drivers', status='manual')]}
        out = io.StringIO()
        with patch('sys.stdin.isatty', return_value=True), patch('builtins.input', side_effect=['D','y']) as prompt, patch.object(upgrade_cli,'check',return_value=report) as check, patch.object(upgrade_cli,'apply_record',return_value='id') as apply, patch.object(upgrade_cli,'ensure_stopped'), contextlib.redirect_stdout(out):
            self.assertEqual(upgrade_cli.main(['--upgrade','--all'],root=self.root),0)
        check.assert_called_once()
        apply.assert_called_once()
        self.assertEqual(prompt.call_count,2)
        self.assertIn('provider reason',out.getvalue())

    def test_disk_full_has_actionable_message_and_full_diagnostics_in_log(self):
        out = io.StringIO()
        error = OSError('Insufficient disk space in /technical/stage: need 999 bytes')
        with patch.object(upgrade_cli,'check',return_value={'components':[row()]}), patch.object(upgrade_cli,'apply_record',side_effect=error), patch.object(upgrade_cli,'ensure_stopped'), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(upgrade_cli.main(['--upgrade','--all','--yes'],root=self.root),1)
        self.assertIn('Free some space',out.getvalue())
        self.assertNotIn('/technical/stage',out.getvalue())
        self.assertIn('/technical/stage',next((self.root/'runtime/upgrade-logs').glob('*.log')).read_text())


    def test_startup_keeps_actionable_error_after_logging(self):
        out = io.StringIO()
        with patch('sys.stdin.isatty',return_value=True), patch('builtins.input',side_effect=['A','y']), patch.object(upgrade_cli,'check',return_value={'components':[row()]}), patch.object(upgrade_cli,'apply_record',side_effect=OSError('Insufficient disk space')), patch.object(upgrade_cli,'ensure_stopped'), contextlib.redirect_stdout(out):
            self.assertFalse(upgrade_cli.startup(self.root,{}))
        self.assertIn('Free some space',out.getvalue())
        self.assertNotIn('Check the saved log for details before retrying',out.getvalue())

    def test_log_header_failure_restores_context_and_closes_file(self):
        from app.upgrade_output import UpgradeLog,current_log
        log=UpgradeLog(self.root)
        with patch.object(log,'write',side_effect=OSError('disk full')),self.assertRaises(OSError):
            with log:
                self.fail('header write must fail')
        self.assertIsNone(current_log())
        self.assertTrue(log.stream.closed)

    def test_log_traceback_failure_restores_context_and_closes_file(self):
        from app.upgrade_output import UpgradeLog,current_log
        log=UpgradeLog(self.root)
        with patch('app.upgrade_output.traceback.print_exception',side_effect=OSError('disk full')),self.assertRaises(OSError):
            with log:
                raise ValueError('original failure')
        self.assertIsNone(current_log())
        self.assertTrue(log.stream.closed)
