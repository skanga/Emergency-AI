"""Execute the host launcher with maintenance arguments and paths containing spaces."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class UpgradeLauncherTests(unittest.TestCase):
    def test_native_launcher_forwards_upgrade_arguments(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(prefix='Emergency launcher ') as temp:
            root = Path(temp)
            for name in ('run.sh', 'run.command', 'run.bat', 'upgrade_recovery.py'):
                shutil.copy2(source / name, root / name)
            (root / 'emergency.py').write_text('import json, sys\nprint(json.dumps(sys.argv[1:]))\n', encoding='utf-8')
            target = str(root / 'other installation')
            cases = [
                ['--check-updates', '--root', target, '--json'],
                ['--upgrade', '--all', '--yes', '--root', target],
                ['--upgrade', '--component', 'llama', '--component', 'app', '--yes', '--root', target],
            ]
            for arguments in cases:
                with self.subTest(arguments=arguments):
                    if os.name == 'nt':
                        # Retain cmd.exe's outer quotes around paths with spaces.
                        command = 'cmd.exe /d /s /c ""' + str(root / 'run.bat') + '" ' + subprocess.list2cmdline(arguments) + '"'
                    else:
                        launcher = 'run.command' if sys.platform == 'darwin' else 'run.sh'
                        command = ['sh', str(root / launcher), *arguments]
                    result = subprocess.run(command, cwd=temp, stdin=subprocess.DEVNULL,
                                            capture_output=True, text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    actual = next(line for line in result.stdout.splitlines() if line.startswith('['))
                    self.assertEqual(json.loads(actual), arguments)


    def test_native_launcher_undo_without_application_imports(self):
        import upgrade_recovery as recovery
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(prefix='Emergency undo ') as temp:
            root = Path(temp)
            for name in ('run.sh', 'run.command', 'run.bat', 'upgrade_recovery.py'):
                shutil.copy2(source/name, root/name)
            (root/'emergency.py').write_text('invalid python !!!')
            (root/'config').mkdir()
            (root/'config/settings.json').write_text(json.dumps({'web_port':0,'llm_port':0,'kiwix_port':0}))
            (root/'original').write_text('old')
            (root/'new').write_text('new')
            tx = recovery.Transaction(root, 'app')
            tx.apply({'original':root/'new'})
            arguments = ['--undo', tx.id, '--yes', '--root', str(root)]
            if os.name == 'nt':
                command = 'cmd.exe /d /s /c ""' + str(root/'run.bat') + '" ' + subprocess.list2cmdline(arguments) + '"'
            else:
                launcher = 'run.command' if sys.platform == 'darwin' else 'run.sh'
                command = ['sh', str(root/launcher), *arguments]
            result = subprocess.run(command, cwd=temp, stdin=subprocess.DEVNULL,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual((root/'original').read_text(),'old')
            self.assertIn('Previous version restored',result.stdout)
