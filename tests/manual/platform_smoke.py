"""Check an installed CPU/GPU backend with one real model response.

Run this on a machine with the backend being claimed. It records operational
evidence; it does not install or update host drivers.
"""

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app import launcher, upgrade_assets
from app.config import platform_key


def _free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def _request_json(url, data=None, timeout=10):
    payload = json.dumps(data).encode('utf-8') if data is not None else None
    request = urllib.request.Request(url, data=payload,
                                     headers={'Content-Type': 'application/json'} if payload else {})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=timeout) as response:
        return json.loads(response.read(2 * 1024 * 1024))


def _probe_output(binary, backend):
    if backend == 'cpu':
        return 'CPU mode: no device probe'
    completed = subprocess.run([binary, '--list-devices'], capture_output=True,
                               text=True, encoding='utf-8', errors='replace', timeout=15,
                               env=launcher._env_for(binary, backend))
    lines = (completed.stdout + '\n' + completed.stderr).splitlines()
    safe = [line.strip() for line in lines if re.match(
        r'^\s*(Available devices:|(?:CUDA|Vulkan|MTL|Metal)\d*:)', line)]
    return '\n'.join(safe)


def _driver_version(backend):
    if backend == 'cuda':
        command = shutil.which('nvidia-smi')
        if command is None and Path('/usr/lib/wsl/lib/nvidia-smi').is_file():
            command = '/usr/lib/wsl/lib/nvidia-smi'
        args = [command, '--query-gpu=driver_version', '--format=csv,noheader'] if command else None
    elif backend == 'vulkan':
        command = shutil.which('vulkaninfo')
        args = [command, '--summary'] if command else None
    else:
        args = None
    if not args:
        return None
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode:
        return None
    if backend == 'cuda':
        return result.stdout.splitlines()[0].strip() if result.stdout.strip() else None
    match = re.search(r'\bdriverVersion\s*[:=]\s*(.+)', result.stdout)
    return match.group(1).strip() if match else None


def run_smoke(root, model_name, backend, output):
    root = Path(root).resolve()
    output = Path(output)
    if backend not in ('cpu', 'cuda', 'vulkan', 'metal'):
        raise ValueError('Expected backend must be cpu, cuda, vulkan, or metal')
    if not isinstance(model_name, str) or Path(model_name).name != model_name or '\\' in model_name or not model_name.endswith('.gguf'):
        raise ValueError('Model must be one GGUF filename in models/')
    model = root/'models'/model_name
    if not model.is_file() or model.stat().st_size == 0:
        raise ValueError('Installed model is missing or empty')

    result = {'status': 'failed', 'expected_backend': backend,
              'host': platform.platform(), 'architecture': platform.machine(),
              'wsl': launcher._is_wsl(), 'platform_key': platform_key(),
              'model': model_name, 'model_sha256': upgrade_assets._hash(model),
              'driver_version': _driver_version(backend)}
    engine = None
    try:
        runtime = root/'runtime/llama.cpp'/(
            platform_key() + ('-'+backend if backend in ('cuda', 'vulkan') else ''))
        release = json.loads((runtime/'release.json').read_text(encoding='utf-8'))
        with patch.object(launcher, 'RUNTIME_DIR', str(root/'runtime')), \
                patch.object(launcher, 'MODELS_DIR', str(root/'models')), \
                patch.object(launcher, 'LOG_DIR', str(root/'logs')), \
                patch.object(launcher, 'CONFIG_DIR', str(root/'config')):
            binary, kind = launcher.find_llama_server(
                backend if backend in ('cuda', 'vulkan') else None)
            if not binary or kind != 'llama.cpp':
                raise RuntimeError('The installed AI engine for this backend is missing')
            try:
                Path(binary).resolve().relative_to((root/'runtime').resolve())
            except ValueError:
                raise RuntimeError('The installed AI engine for this backend is missing')
            result['engine_tag'] = release.get('tag')
            result['engine_sha256'] = upgrade_assets._hash(binary)
            result['device_probe'] = _probe_output(binary, backend)
            if backend != 'cpu':
                devices, reason = launcher.gpu_devices(binary, backend)
                result['devices'] = devices
                result['probe_reason'] = reason
                if not devices:
                    raise RuntimeError('No usable '+backend+' device: '+reason)

            port = _free_port()
            engine = launcher.Launcher({'llm_acceleration': backend,
                'llm_port': port, 'llm_context': 512, 'llm_max_tokens': 64},
                say=lambda message: None)
            if not engine.start_llm(model_name):
                raise RuntimeError('The installed AI engine did not start')
            result['selected_backend'] = engine.llm_acceleration
            if engine.llm_acceleration != backend:
                raise RuntimeError('Expected '+backend+' but selected '+str(engine.llm_acceleration))

            deadline = time.monotonic() + 180
            while True:
                try:
                    if _request_json('http://127.0.0.1:%d/health' % port)['status'] == 'ok':
                        break
                except (OSError, ValueError, KeyError):
                    pass
                if time.monotonic() >= deadline:
                    raise TimeoutError('AI engine health check timed out')
                time.sleep(1)
            start = time.monotonic()
            answer = _request_json('http://127.0.0.1:%d/v1/chat/completions' % port,
                {'messages': [{'role': 'user', 'content': 'Say hello in one sentence.'}],
                 'temperature': 0, 'max_tokens': 1,
                 'chat_template_kwargs': {'enable_thinking': False}}, timeout=120)
            content = answer['choices'][0]['message'].get('content')
            tokens = answer.get('usage', {}).get('completion_tokens', 0)
            if not content and not tokens:
                raise RuntimeError('The model did not generate a token')
            result['generation_seconds'] = round(time.monotonic()-start, 2)
            result['generated_tokens'] = tokens
            result['response_received'] = True
            result['status'] = 'passed'
            return result
    except Exception as error:
        result['error'] = str(error)
        raise
    finally:
        if engine is not None:
            engine.stop()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, help='installation folder')
    parser.add_argument('--model', required=True, help='GGUF filename in models/')
    parser.add_argument('--backend', required=True, choices=('cpu', 'cuda', 'vulkan', 'metal'))
    parser.add_argument('--output', required=True, help='JSON evidence file')
    args = parser.parse_args()
    try:
        run_smoke(args.root, args.model, args.backend, args.output)
    except Exception as error:
        print('Platform smoke failed: '+str(error), file=sys.stderr)
        print('Evidence: '+args.output, file=sys.stderr)
        return 1
    print('Platform smoke passed. Evidence: '+args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
