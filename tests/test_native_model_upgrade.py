"""Opt-in real CPU llama version transition with a verified GGUF model."""

import json
import os
from pathlib import Path
import platform as host_platform
import shutil
import tempfile
import unittest
from unittest.mock import patch

from app import downloads, updates, upgrade_assets
from app.config import platform_key
from app.prepare import _llama_pick
from upgrade_recovery import rollback


FIXTURE = Path(__file__).parent/'fixtures/native-runtime-releases.json'
SOURCE = Path(__file__).resolve().parents[1]


class NativeModelMetadataTests(unittest.TestCase):
    def test_two_distinct_reviewed_cpu_builds_cover_native_platforms(self):
        fixture = json.loads(FIXTURE.read_text(encoding='utf-8'))
        old = fixture['llama']
        new = fixture['llama_next']
        self.assertLess(int(old['tag_name'][1:]), int(new['tag_name'][1:]))
        for release in (old, new):
            for asset in release['assets']:
                self.assertRegex(asset['digest'], r'^sha256:[a-f0-9]{64}$')
                self.assertGreater(asset['size'], 0)
                self.assertTrue(asset['browser_download_url'].startswith(
                    'https://github.com/ggml-org/llama.cpp/releases/download/'+release['tag_name']+'/'))
            tuples = [(a['name'], a['browser_download_url'], a['size'])
                      for a in release['assets']]
            for platform in ('linux-x86_64', 'linux-arm64', 'macos-x86_64',
                             'macos-arm64', 'windows-x86_64', 'windows-arm64'):
                self.assertIsNotNone(_llama_pick(platform, tuples, 'cpu'), platform)


@unittest.skipUnless(os.environ.get('EMERGENCY_NATIVE_MODEL_TESTS') == '1',
                     'requires opt-in verified downloads and real model execution')
class NativeModelUpgradeTests(unittest.TestCase):
    def test_older_llama_upgrades_with_model_and_rolls_back(self):
        releases = json.loads(FIXTURE.read_text(encoding='utf-8'))
        platform = platform_key()
        self.assertIn(platform, ('linux-x86_64', 'linux-arm64', 'macos-x86_64',
                                 'macos-arm64', 'windows-x86_64', 'windows-arm64'))
        model_entry = next(m for m in json.loads((SOURCE/'config/models.json').read_text())['models']
                           if m['id'] == 'lfm3-1.7b')
        self.assertRegex(model_entry['sha256'], r'^[a-f0-9]{64}$')
        self.assertRegex(model_entry['revision'], r'^[a-f0-9]{40}$')
        self.assertIn(model_entry['revision'], model_entry['url'])

        def candidate(release, installed_tag):
            baseline = {'platform': platform, 'path': 'runtime/llama.cpp/'+platform,
                        'tag': installed_tag, 'asset': 'previous', 'backend': 'cpu'}
            row = updates._llama(updates._row('llama', baseline), 60,
                                 fetch_json=lambda url, timeout: [release])
            self.assertEqual(row['status'], 'available', row.get('reason'))
            return row['candidate']

        old_candidate = candidate(releases['llama'], 'b0')
        new_candidate = candidate(releases['llama_next'], releases['llama']['tag_name'])
        with tempfile.TemporaryDirectory() as temp:
            workspace = Path(temp)
            cache = Path(os.environ.get('EMERGENCY_NATIVE_MODEL_CACHE') or workspace/'cache')
            cache.mkdir(parents=True, exist_ok=True)
            old_archive = cache/old_candidate['asset']
            new_archive = cache/new_candidate['asset']
            for item, archive in ((old_candidate, old_archive), (new_candidate, new_archive)):
                downloads.download(item['url'], str(archive),
                                   expected_size=item['size'], sha256=item['sha256'])
            model_cache = cache/model_entry['file']
            downloads.download(model_entry['url'], str(model_cache),
                               expected_size=model_entry['size_bytes'],
                               sha256=model_entry['sha256'])

            root = workspace/'installation'
            root.mkdir()
            shutil.copytree(SOURCE/'config', root/'config')
            (root/'config/settings.local.json').write_text(
                json.dumps({'model_file': model_entry['file']}), encoding='utf-8')
            (root/'models').mkdir()
            model = root/'models'/model_entry['file']
            shutil.copy2(model_cache, model)
            extracted = workspace/'old-extracted'
            upgrade_assets._extract(old_archive, extracted, materialize_links=True)
            entries = list(extracted.iterdir())
            content = entries[0] if len(entries) == 1 and entries[0].is_dir() else extracted
            relative = old_candidate['path']
            target = root/relative
            target.parent.mkdir(parents=True)
            shutil.move(str(content), str(target))
            (target/'release.json').write_text(json.dumps({
                'tag': old_candidate['tag'], 'asset': old_candidate['asset'],
                'model_check': 'passed'}), encoding='utf-8')
            installed = dict(old_candidate, path=relative)
            manifest = root/'runtime/installation.json'
            manifest.write_text(json.dumps({'schema_version': 1,
                                            'components': {'llama': installed}}), encoding='utf-8')
            old_binary_hash = upgrade_assets._hash(upgrade_assets._binary(target, 'llama-server'))
            upgrade_assets.verify_model(root, model, runtime=target, backend='cpu')

            def cached_download(url, destination, **kwargs):
                self.assertEqual(url, new_candidate['url'])
                self.assertEqual(kwargs['sha256'], new_candidate['sha256'])
                self.assertEqual(kwargs['expected_size'], new_candidate['size'])
                shutil.copy2(new_archive, destination)
                return destination

            with patch('app.downloads.download', side_effect=cached_download), \
                    patch.object(upgrade_assets, 'verify_model', wraps=upgrade_assets.verify_model) as probe:
                transaction = upgrade_assets.upgrade(root, {'component': 'llama',
                    'status': 'available', 'installed': installed, 'candidate': new_candidate})
            self.assertTrue(any(call.kwargs.get('phase') == 'installed' for call in probe.call_args_list))
            release = json.loads((target/'release.json').read_text(encoding='utf-8'))
            self.assertEqual(release['tag'], new_candidate['tag'])
            self.assertEqual(release['model_check'], 'passed')
            self.assertNotEqual(upgrade_assets._hash(upgrade_assets._binary(target, 'llama-server')),
                                old_binary_hash)
            upgrade_assets.verify_model(root, model, runtime=target, backend='cpu')

            rollback(root, transaction)
            self.assertEqual(upgrade_assets._hash(upgrade_assets._binary(target, 'llama-server')),
                             old_binary_hash)
            self.assertEqual(json.loads((target/'release.json').read_text())['tag'],
                             old_candidate['tag'])
            upgrade_assets.verify_model(root, model, runtime=target, backend='cpu')
            evidence = os.environ.get('EMERGENCY_NATIVE_MODEL_EVIDENCE')
            if evidence:
                Path(evidence).write_text(json.dumps({
                    'platform': platform, 'host': host_platform.platform(),
                    'old_tag': old_candidate['tag'], 'new_tag': new_candidate['tag'],
                    'old_sha256': old_candidate['sha256'],
                    'new_sha256': new_candidate['sha256'],
                    'model_sha256': upgrade_assets._hash(model),
                    'checks': ['old_model_load', 'installed_model_load',
                               'post_upgrade_model_load', 'rollback_model_load'],
                }, indent=2), encoding='utf-8')
