"""The upgrade screen names software and explains each real validation stage."""
import contextlib
import io
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from app import upgrade_assets, upgrade_menu, upgrade_output
from tests.test_upgrade_menu import row


class UpgradePolishTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_preview_names_software_versions_and_explains_alternatives_once(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            upgrade_menu.show_preview([row(backend=b) for b in ('cpu', 'cuda', 'vulkan', 'metal')], [])
        for version in ('CPU', 'NVIDIA', 'Vulkan', 'Apple'):
            self.assertIn('AI engine — ' + version + ' version', out.getvalue())
        self.assertEqual(out.getvalue().count('alternative versions of the software'), 1)
        self.assertNotIn('driver', out.getvalue())

    def test_model_checks_name_downloaded_and_installed_versions(self):
        model = self.root/'model.gguf'; model.write_bytes(b'GGUFtest')
        binary = self.root/('llama-cli.exe' if os.name == 'nt' else 'llama-cli'); binary.write_bytes(b'fake')
        out = io.StringIO()
        with contextlib.redirect_stdout(out), upgrade_output.UpgradeLog(self.root) as log, patch.object(upgrade_assets.subprocess, 'run'):
            upgrade_assets.verify_model(self.root, model, runtime=self.root, phase='downloaded')
            upgrade_assets.verify_model(self.root, model, runtime=self.root, phase='installed')
        text = out.getvalue()
        self.assertIn('Testing the downloaded version with your model', text)
        self.assertIn('Checking the installed version with your model', text)
        self.assertEqual(text.count('Each model test has a two-minute limit'), 1)
        self.assertEqual(text.count('Test completed after'), 2)
        self.assertIn('Test completed after', log.path.read_text())

    def test_elapsed_reporter_stops_after_real_child_timeout(self):
        out = io.StringIO()
        reported = threading.Event()
        with contextlib.redirect_stdout(out), upgrade_output.UpgradeLog(self.root) as log:
            say = log.say

            def record(message):
                say(message)
                if 'Still testing' in message:
                    reported.set()

            with patch.object(log, 'say', side_effect=record):
                with self.assertRaises(subprocess.TimeoutExpired):
                    with upgrade_output.model_test_progress('Checking test', interval=.02):
                        self.assertTrue(reported.wait(5), 'Progress reporter did not run')
                        upgrade_output.run_logged([sys.executable, '-c', 'import time; time.sleep(30)'], timeout=.1)
            after = out.getvalue()
        self.assertIn('Still testing', after)
        self.assertIn('Test stopped after', after)
        self.assertNotIn('Test completed', after)
        self.assertFalse(any(t.name == 'upgrade-model-progress' for t in threading.enumerate()))
        self.assertEqual(after, out.getvalue())

    def test_elapsed_uses_monotonic_time_and_joins_on_keyboard_interrupt(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), upgrade_output.UpgradeLog(self.root), patch.object(upgrade_output.time, 'monotonic', side_effect=[10, 12.5]):
            with self.assertRaises(KeyboardInterrupt):
                with upgrade_output.model_test_progress('Checking test'):
                    raise KeyboardInterrupt()
        self.assertIn('Test stopped after 2.5 seconds', out.getvalue())
        self.assertFalse(any(t.name == 'upgrade-model-progress' for t in threading.enumerate()))

    def test_start_and_undo_commands_target_installation_with_spaces(self):
        target = self.root/"other installation's files"
        for platform, filename in [('linux','run.sh'), ('darwin','run.command')]:
            with self.subTest(platform=platform), patch.object(upgrade_menu.sys, 'platform', platform):
                start, undo = upgrade_menu.launcher_commands(target)
                self.assertEqual(shlex.split(start), ['sh',str(target.resolve()/filename)])
                self.assertEqual(shlex.split(undo), ['sh',str(target.resolve()/filename),'--undo'])
        with patch.object(upgrade_menu.sys, 'platform', 'win32'):
            start, undo = upgrade_menu.launcher_commands(target)
            self.assertIn('run.bat', start)
            self.assertTrue(start.startswith('& '))
            self.assertEqual(undo,start+' --undo')

    def test_companion_download_has_its_own_label(self):
        out=io.StringIO()
        candidate={'url':'https://example.com/support.zip','sha256':'a'*64,'size':1}
        with contextlib.redirect_stdout(out), upgrade_output.UpgradeLog(self.root), patch('app.downloads.download'), patch.object(upgrade_assets.Path,'is_file',return_value=False):
            with self.assertRaises(ValueError):
                upgrade_assets._download(candidate,self.root,description='required NVIDIA support files')
        self.assertIn('Downloading required NVIDIA support files',out.getvalue())

    def test_reporter_write_failure_is_joined_and_does_not_mask_probe_failure(self):
        for fail_probe in (False, True):
            with self.subTest(fail_probe=fail_probe), contextlib.redirect_stdout(io.StringIO()), upgrade_output.UpgradeLog(self.root) as log:
                reported = threading.Event()
                original = log.say
                def say(text):
                    if 'Still testing' in text:
                        reported.set()
                        raise OSError('reporting disk full')
                    original(text)
                with patch.object(log, 'say', side_effect=say):
                    expected = ValueError if fail_probe else OSError
                    with self.assertRaisesRegex(expected, 'probe failed' if fail_probe else 'reporting disk full'):
                        with upgrade_output.model_test_progress('Checking test', interval=.01):
                            self.assertTrue(reported.wait(2))
                            if fail_probe:
                                raise ValueError('probe failed')
                self.assertFalse(any(t.name == 'upgrade-model-progress' for t in threading.enumerate()))

    def test_no_active_log_starts_no_reporter(self):
        with patch.object(upgrade_output.threading, 'Thread') as thread:
            with upgrade_output.model_test_progress('Checking test'):
                pass
        thread.assert_not_called()

    def test_success_commands_target_external_installation(self):
        from app import upgrade_cli
        target = self.root/'other installation'; target.mkdir()
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(upgrade_cli, 'apply_record', return_value='id'), patch.object(upgrade_cli, 'ensure_stopped'):
            upgrade_cli.perform(target, {'components':[row()]}, ['llama'], yes=True)
        start, undo = upgrade_menu.launcher_commands(target)
        self.assertIn(start, out.getvalue())
        self.assertIn(undo, out.getvalue())
