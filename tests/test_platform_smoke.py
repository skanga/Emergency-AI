import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import launcher
from app.config import platform_key, exe
from tests.manual import platform_smoke


class PlatformSmokeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root/'models').mkdir()
        (self.root/'models/test.gguf').write_bytes(b'GGUFtest')
        folder = self.root/'runtime/llama.cpp'/(platform_key()+'-cuda')
        folder.mkdir(parents=True)
        self.binary = folder/exe('llama-server')
        self.binary.write_bytes(b'engine')
        (folder/'release.json').write_text('{"tag":"b12887"}')
        self.output = self.root/'evidence.json'
        self.stopped = False

    def test_success_records_backend_binary_model_and_response(self):
        outer = self

        class FakeLauncher:
            def __init__(self, settings, say):
                self.settings = settings
                self.llm_acceleration = 'cuda'

            def start_llm(self, name):
                outer.assertEqual(name, 'test.gguf')
                return True

            def stop(self):
                outer.stopped = True

        with patch.object(platform_smoke.launcher, 'Launcher', FakeLauncher), \
                patch.object(platform_smoke.launcher, 'find_llama_server', return_value=(str(self.binary), 'llama.cpp')), \
                patch.object(platform_smoke.launcher, 'gpu_devices', return_value=([('CUDA0', 'Test GPU')], '')), \
                patch.object(platform_smoke, '_probe_output', return_value='Available devices:\n  CUDA0: Test GPU'), \
                patch.object(platform_smoke, '_driver_version', return_value='123.45'), \
                patch.object(platform_smoke, '_free_port', return_value=18091), \
                patch.object(platform_smoke, '_request_json', side_effect=[
                    {'status': 'ok'}, {'choices': [{'message': {'content': ''}}],
                                      'usage': {'completion_tokens': 1}}]) as request:
            result = platform_smoke.run_smoke(self.root, 'test.gguf', 'cuda', self.output)
        self.assertEqual(request.call_args.args[1]['max_tokens'], 1)
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['selected_backend'], 'cuda')
        self.assertEqual(result['device_probe'], 'Available devices:\n  CUDA0: Test GPU')
        self.assertEqual(result['engine_tag'], 'b12887')
        self.assertEqual(result['driver_version'], '123.45')
        self.assertEqual(result['generated_tokens'], 1)
        self.assertTrue(result['model_sha256'])
        self.assertTrue(result['engine_sha256'])
        self.assertTrue(self.stopped)
        self.assertEqual(json.loads(self.output.read_text())['status'], 'passed')

    def test_unexpected_cpu_fallback_fails_and_records_evidence(self):
        class FakeLauncher:
            def __init__(self, settings, say):
                self.llm_acceleration = 'cpu'

            def start_llm(self, name):
                return True

            def stop(self):
                pass

        with patch.object(platform_smoke.launcher, 'Launcher', FakeLauncher), \
                patch.object(platform_smoke.launcher, 'find_llama_server', return_value=(str(self.binary), 'llama.cpp')), \
                patch.object(platform_smoke.launcher, 'gpu_devices', return_value=([('CUDA0', 'Test GPU')], '')), \
                patch.object(platform_smoke, '_probe_output', return_value='CUDA0: Test GPU'), \
                patch.object(platform_smoke, '_driver_version', return_value=None), \
                patch.object(platform_smoke, '_free_port', return_value=18091):
            with self.assertRaisesRegex(RuntimeError, 'selected cpu'):
                platform_smoke.run_smoke(self.root, 'test.gguf', 'cuda', self.output)
        self.assertEqual(json.loads(self.output.read_text())['status'], 'failed')


class DeviceOutputFixtureTests(unittest.TestCase):
    def test_real_wsl_cuda_probe_output_is_parsed(self):
        import subprocess
        fixture = (Path(__file__).parent/'fixtures/device-probes/wsl2-cuda.txt').read_text()
        with tempfile.TemporaryDirectory() as temp, \
                patch.object(launcher, 'LOG_DIR', temp), \
                patch.object(launcher, '_ensure_exec'), \
                patch.object(launcher.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, fixture, '')):
            devices, reason = launcher.gpu_devices('/kit/llama-server', 'cuda')
        self.assertEqual(reason, '')
        self.assertEqual(devices[0][0], 'CUDA0')
        self.assertIn('NVIDIA RTX PRO 2000', devices[0][1])

    def test_real_wsl_vulkan_probe_reports_no_usable_device(self):
        import subprocess
        fixture = (Path(__file__).parent/'fixtures/device-probes/wsl2-vulkan-none.txt').read_text()
        with tempfile.TemporaryDirectory() as temp, \
                patch.object(launcher, 'LOG_DIR', temp), \
                patch.object(launcher, '_ensure_exec'), \
                patch.object(launcher.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, fixture, '')):
            devices, reason = launcher.gpu_devices('/kit/llama-server', 'vulkan')
        self.assertEqual(devices, [])
        self.assertEqual(reason, 'no usable devices reported')
