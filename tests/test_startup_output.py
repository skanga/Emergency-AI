"""Startup diagnostics stay off the console, including browser child output."""
import contextlib
import io
import os
import shlex
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from app import startup_output


class StartupOutputTests(unittest.TestCase):
    def setUp(self):
        self.folder = self.enterContext(tempfile.TemporaryDirectory())
        self.output = startup_output.StartupOutput(self.folder)

    def test_say_is_logged_and_details_are_not_printed(self):
        console = io.StringIO()
        with contextlib.redirect_stdout(console):
            self.output.say('AI ready using cuda.')
            self.output.detail('technical retry detail')
        self.assertEqual(console.getvalue(), 'AI ready using cuda.\n')
        self.assertIn('technical retry detail', Path(self.output.path).read_text())

    def test_browser_child_output_goes_to_log(self):
        command = [sys.executable, '-c', "import sys; print('browser stdout'); print('browser stderr', file=sys.stderr)"]
        console = io.StringIO()
        with patch.object(startup_output, 'browser_commands', return_value=[command]), contextlib.redirect_stdout(console):
            self.assertTrue(self.output.open_browser('http://127.0.0.1:8090/'))
        self.assertEqual(console.getvalue(), '')
        log = Path(self.output.path).read_text()
        self.assertIn('browser stdout', log)
        self.assertIn('browser stderr', log)

    def test_failed_wsl_opener_falls_back(self):
        with patch.object(startup_output, 'browser_commands', return_value=[['wslview', 'url'], ['native', 'url']]), \
                patch.object(startup_output.subprocess, 'run', side_effect=[OSError('missing'), Mock(returncode=0)]) as run:
            self.assertTrue(self.output.open_browser('url'))
        self.assertEqual(run.call_count, 2)
        self.assertIn('missing', Path(self.output.path).read_text())

    def test_failure_and_timeout_return_false(self):
        for result in (Mock(returncode=1), subprocess.TimeoutExpired('browser', 20)):
            with self.subTest(result=result), patch.object(startup_output, 'browser_commands', return_value=[['browser']]), \
                    patch.object(startup_output.subprocess, 'run') as run:
                if isinstance(result, Exception):
                    run.side_effect = result
                else:
                    run.return_value = result
                self.assertFalse(self.output.open_browser('url'))

    def test_wsl_prefers_host_browser_then_native_fallback(self):
        with patch.object(startup_output, '_is_wsl', return_value=True), \
                patch.object(startup_output.shutil, 'which', side_effect=lambda name: '/bin/' + name):
            commands = startup_output.browser_commands('http://localhost:8090/?lang=en')
        self.assertEqual(commands[0][0], '/bin/wslview')
        self.assertEqual(commands[1][:2], ['/bin/rundll32.exe', 'url.dll,FileProtocolHandler'])
        self.assertEqual(commands[-1][0], sys.executable)
        self.assertIn('http://localhost:8090/?lang=en', commands[-1])

    def test_native_opener_uses_standard_library_for_each_platform(self):
        for platform in ('linux', 'win32', 'darwin'):
            with self.subTest(platform=platform), patch.object(startup_output.sys, 'platform', platform), \
                    patch.object(startup_output, '_is_wsl', return_value=False):
                commands = startup_output.browser_commands('http://localhost:8090/')
            self.assertEqual(len(commands), 1)
            self.assertIn('webbrowser.open', commands[0][2])

    def test_log_failure_does_not_prevent_startup(self):
        with patch.object(startup_output, 'open', side_effect=OSError('read only'), create=True):
            self.output.detail('message')
        self.assertIsNone(self.output.path)


    @unittest.skipIf(sys.platform == 'win32', 'POSIX BROWSER command quoting')
    def test_standard_browser_helper_captures_real_child_diagnostics(self):
        script = Path(self.folder) / 'fake_browser.py'
        script.write_text("import sys; print('browser diagnostic', file=sys.stderr)\n")
        browser = shlex.join([sys.executable, str(script)]) + ' %s'
        console = io.StringIO()
        with patch.dict(os.environ, {'BROWSER': browser}), \
                patch.object(startup_output, '_is_wsl', return_value=False), contextlib.redirect_stdout(console):
            self.assertTrue(self.output.open_browser('http://127.0.0.1:8090/'))
        self.assertEqual(console.getvalue(), '')
        self.assertIn('browser diagnostic', Path(self.output.path).read_text())
