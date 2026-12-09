"""Startup reuses only our server and preserves CLI subcommands and text."""

import argparse
import contextlib
import io
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from unittest.mock import Mock, patch

import emergency


class StartCommandTests(unittest.TestCase):
    def test_offline_web_server_does_not_require_reverse_dns(self):
        from app.server import serve
        with patch("socket.getfqdn", side_effect=OSError("DNS unavailable")):
            server = serve(Mock(), {}, port=0)
            server.server_close()

    def test_fresh_offline_kit_serves_guides_and_second_start_reuses_it(self):
        with tempfile.TemporaryDirectory(prefix="Emergency fresh kit ") as folder:
            root = Path(folder)
            source = Path(emergency.__file__).parent
            for name in ("app", "config", "web", "knowledge"):
                shutil.copytree(source / name, root / name, ignore=shutil.ignore_patterns("__pycache__", "settings.local.json"))
            shutil.copy2(source / "emergency.py", root / "emergency.py")
            shutil.copy2(source / "upgrade_recovery.py", root / "upgrade_recovery.py")
            settings = root / "config" / "settings.json"
            cfg = json.loads(settings.read_text(encoding="utf-8"))
            cfg.update(llm_backend="none", kiwix_enabled=False)
            settings.write_text(json.dumps(cfg), encoding="utf-8")
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            command = [sys.executable, "-B", "-u", str(root / "emergency.py"), "--no-browser", "--port", str(port)]
            proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            try:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                url = f"http://127.0.0.1:{port}/api/guides?lang=en"
                deadline = time.monotonic() + 30
                while True:
                    try:
                        with opener.open(url, timeout=1) as response:
                            guides = json.load(response)
                        break
                    except OSError:
                        if proc.poll() is not None or time.monotonic() >= deadline:
                            proc.terminate()
                            log, _ = proc.communicate(timeout=10)
                            self.fail("Fresh kit did not open its guide interface:\n" + log.decode("utf-8", "replace"))
                        time.sleep(0.1)
                self.assertTrue(guides)
                self.assertFalse((root / "runtime" / "setup.json").exists())
                again = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
                self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
                self.assertIn(b"UI already running", again.stdout)
            finally:
                proc.terminate()
                output, _ = proc.communicate(timeout=10)
            self.assertIn(b"No interactive terminal", output)

    def test_default_start_options_and_prepare_resume(self):
        for argv, command in ((["--no-browser"], "cmd_start"),
                              (["prepare", "--resume"], "cmd_prepare"),
                              (["ask", "how", "to", "start"], "cmd_ask")):
            with self.subTest(argv=argv), patch("sys.argv", ["emergency.py"] + argv), \
                    patch.object(emergency, command, return_value=0) as handler:
                self.assertEqual(emergency.main(), 0)
                args = handler.call_args.args[0]
                if command == "cmd_ask":
                    self.assertEqual(args.text, ["how", "to", "start"])
                if command == "cmd_prepare":
                    self.assertTrue(args.resume)

    def test_local_only_option_selects_loopback(self):
        with patch('sys.argv', ['emergency.py', '--local-only']), patch.object(emergency, 'cmd_start', return_value=0) as start:
            self.assertEqual(emergency.main(), 0)
        self.assertEqual(start.call_args.args[0].host, '127.0.0.1')

    def test_default_server_binds_all_interfaces(self):
        from app.server import serve
        httpd = serve(Mock(), {}, port=0)
        self.addCleanup(httpd.server_close)
        self.assertEqual(httpd.server_address[0], '0.0.0.0')

    def test_connection_info_uses_real_bound_port_and_lan_address(self):
        output = io.StringIO()
        with patch.object(emergency, 'lan_ip', return_value='192.168.10.25'):
            emergency.print_connection_info('0.0.0.0', 45678, 'en', output)
        self.assertIn('http://127.0.0.1:45678/?lang=en', output.getvalue())
        self.assertIn('http://192.168.10.25:45678/?lang=en', output.getvalue())
        self.assertNotIn('http://0.0.0.0', output.getvalue())
        self.assertIn('\u2588', output.getvalue())
        self.assertIn('Scan with a phone on the same network:', output.getvalue())

    def test_local_only_and_missing_network_do_not_print_misleading_qr(self):
        for host, ip in (('127.0.0.1', '192.168.10.25'), ('0.0.0.0', None)):
            output = io.StringIO()
            with self.subTest(host=host), patch.object(emergency, 'lan_ip', return_value=ip):
                emergency.print_connection_info(host, 8090, 'en', output)
            self.assertNotIn('\u2588', output.getvalue())
            self.assertNotIn('http://0.0.0.0', output.getvalue())

    def test_existing_server_cannot_silently_ignore_local_only_option(self):
        args = argparse.Namespace(lang='en', host='127.0.0.1', port=8090, no_browser=True, no_engines=True)
        response = Mock()
        response.headers = {'Server': 'Emergency-AI/1.0', 'X-Emergency-AI-Bind': '0.0.0.0'}
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        output = io.StringIO()
        with patch('app.launcher.port_in_use', return_value=True), patch('app.net.open_url', return_value=response), \
                patch.object(emergency, 'lan_ip', return_value='192.168.10.25'), contextlib.redirect_stdout(output):
            self.assertEqual(emergency.cmd_start(args, {}), 1)
        self.assertIn('restart', output.getvalue())
        self.assertNotIn('192.168.10.25', output.getvalue())
        self.assertNotIn('\u2588', output.getvalue())

    def test_occupied_port_checked_before_setup_or_engine_launch(self):
        args = argparse.Namespace(lang="en", host=None, port=8090, no_browser=True, no_engines=False)
        for server_name, expected in (("Emergency-AI/1.0", 0), ("Survival-AI/1.0", 1), ("UnrelatedService/1.0", 1)):
            response = Mock()
            response.headers = {"Server": server_name, "X-Emergency-AI-Bind": "0.0.0.0"}
            response.__enter__ = Mock(return_value=response)
            response.__exit__ = Mock(return_value=False)
            with self.subTest(server=server_name), contextlib.redirect_stdout(io.StringIO()), \
                    patch("app.launcher.port_in_use", return_value=True), \
                    patch("app.net.open_url", return_value=response), \
                    patch("app.server.serve", side_effect=OSError("occupied")), \
                    patch("app.startup.ensure_ready") as setup, patch("app.launcher.Launcher") as launcher:
                self.assertEqual(emergency.cmd_start(args, {}), expected)
                setup.assert_not_called()
                launcher.assert_not_called()


class StartupReadinessTests(unittest.TestCase):
    def test_launcher_checks_for_ready_model_on_occupied_port(self):
        from app.launcher import Launcher
        for response, ready in (({'status': 'ok'}, False), ({'data': []}, False),
                                ({'data': [{'id': 'local-model'}]}, True)):
            with self.subTest(response=response), patch('app.launcher.port_in_use', return_value=True), \
                    patch('app.llm.get_json', return_value=response) as probe:
                messages = []
                launcher = Launcher({'llm_port': 8123}, say=messages.append)
                self.assertEqual(launcher.start_llm(), ready)
                probe.assert_called_once_with('http://127.0.0.1:8123/v1/models', timeout=2)
                self.assertIn('already running' if ready else 'occupied', messages[0])

    def test_summary_names_the_running_model_using_catalog_title(self):
        engine = Mock()
        engine.llm.return_value = object()
        engine.kiwix_ok.return_value = True
        launcher = Mock(llm_model='Qwen_Qwen3.5-9B-Q4_K_M.gguf')
        messages = emergency.startup_summary(engine, launcher, {}, 'en')
        self.assertIn('AI model: Qwen3.5 9B (Q4_K_M)', messages)
        self.assertNotIn('Qwen_Qwen3.5-9B-Q4_K_M.gguf', '\n'.join(messages))

    def test_summary_does_not_name_a_model_when_ai_is_unavailable(self):
        engine = Mock()
        engine.llm.return_value = None
        engine.kiwix_ok.return_value = True
        launcher = Mock(llm_model='Qwen_Qwen3.5-9B-Q4_K_M.gguf', llm_process=None)
        messages = emergency.startup_summary(engine, launcher, {}, 'en')
        self.assertFalse(any('AI model:' in message for message in messages))

    def test_summary_reports_actual_availability_and_loading(self):
        for ai, libraries, loading, expected in (
            (True, True, False, 'Emergency AI is ready.'),
            (False, True, False, 'AI is unavailable'),
            (True, False, False, 'Offline libraries are unavailable'),
            (False, True, True, 'AI is still loading'),
        ):
            with self.subTest(ai=ai, libraries=libraries, loading=loading):
                engine = Mock()
                engine.llm.return_value = object() if ai else None
                engine.kiwix_ok.return_value = libraries
                launcher = Mock()
                launcher.llm_process = Mock() if loading else None
                if loading:
                    launcher.llm_process.poll.return_value = None
                messages = emergency.startup_summary(engine, launcher, {}, 'en')
                self.assertIn(expected, '\n'.join(messages))
                if not (ai and libraries):
                    self.assertNotIn('Emergency AI is ready.', messages)
                    self.assertIn('Built-in guides remain available.', messages)

    def test_disabled_components_are_not_reported_as_failures(self):
        messages = emergency.startup_summary(Mock(), Mock(),
                    {'llm_backend': 'none', 'kiwix_enabled': False}, 'en')
        self.assertIn('AI is turned off.', messages)
        self.assertIn('Offline libraries are turned off.', messages)
        self.assertNotIn('unavailable', '\n'.join(messages))

    def test_browser_failure_is_one_actionable_message(self):
        output = Mock()
        output.open_browser.return_value = False
        emergency.launch_browser('http://127.0.0.1:8090/', output, 'en').join(timeout=2)
        messages = [call.args[0] for call in output.say.call_args_list]
        failures = [message for message in messages if 'Could not open' in message]
        self.assertEqual(len(failures), 1)
        self.assertIn('http://127.0.0.1:8090/', failures[0])

    def test_startup_keeps_hardware_details_and_logs_partial_availability(self):
        from app.startup_output import StartupOutput
        args = argparse.Namespace(lang='en', host='127.0.0.1', port=0,
                                  no_browser=True, no_engines=False)
        with tempfile.TemporaryDirectory() as folder:
            transcript = StartupOutput(folder)
            launcher = Mock(llm_process=None)
            hardware = 'Starting AI with cuda: NVIDIA Test GPU (8150 MiB, 7033 MiB free)'
            launcher.start_llm.side_effect = lambda: transcript.say(hardware)
            engine = Mock()
            engine.llm.return_value = None
            engine.kiwix_ok.return_value = True
            server = Mock(server_address=('127.0.0.1', 45678))
            server.serve_forever.side_effect = KeyboardInterrupt
            console = io.StringIO()
            with patch('app.startup_output.StartupOutput', return_value=transcript), \
                    patch('app.startup.ensure_ready', return_value={}), \
                    patch('app.launcher.Launcher', return_value=launcher), \
                    patch('app.engine.Engine', return_value=engine), \
                    patch('app.models.ModelManager'), patch('app.server.serve', return_value=server), \
                    patch.object(emergency, 'platform_key', return_value='linux-x86_64'), \
                    patch.object(emergency, 'launch_browser') as browser, contextlib.redirect_stdout(console):
                emergency.cmd_start(args, {})
            text = console.getvalue()
            self.assertIn(hardware, text)
            self.assertIn('linux-x86_64', text)
            self.assertIn('AI is unavailable', text)
            self.assertIn('Keep this window open', text)
            self.assertNotIn('Emergency AI is ready.', text)
            self.assertIn('AI is unavailable', Path(transcript.path).read_text())
            self.assertIn(hardware, Path(transcript.path).read_text())
            browser.assert_not_called()
            server.server_close.assert_called_once()
            launcher.stop.assert_called_once()
