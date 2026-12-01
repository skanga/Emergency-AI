"""Undo stays usable even when application imports are broken."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import upgrade_recovery as recovery


class UpgradeUndoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root/'config').mkdir()
        (self.root/'config/settings.json').write_text(json.dumps({'web_port':0,'llm_port':0,'kiwix_port':0}))
        (self.root/'original').write_text('old')
        (self.root/'new').write_text('new')
        self.tx = recovery.Transaction(self.root, 'app')
        self.tx.apply({'original':self.root/'new'})

    def test_menu_decline_and_invalid_choice_make_no_changes(self):
        with patch('sys.stdin.isatty', return_value=True), patch('builtins.input', side_effect=['99','1','n']), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(recovery.launch(['--undo'], root=self.root), 0)
        self.assertEqual((self.root/'original').read_text(),'new')

    def test_explicit_undo_works_without_app_imports(self):
        (self.root/'emergency.py').write_text('invalid !!!')
        result = subprocess.run([sys.executable, str(Path(recovery.__file__)), '--launch', '--undo', self.tx.id, '--yes', '--root', str(self.root)], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual((self.root/'original').read_text(),'old')
        self.assertIn('Previous version restored',result.stdout)
        self.assertTrue(list((self.root/'runtime/upgrade-logs').glob('*.log')))

    def test_noninteractive_undo_needs_explicit_id_and_approval(self):
        with patch('sys.stdin.isatty', return_value=False), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(recovery.launch(['--undo','--yes'],root=self.root),1)
            self.assertEqual(recovery.launch(['--undo',self.tx.id],root=self.root),1)
        self.assertEqual((self.root/'original').read_text(),'new')

    def test_pending_transaction_can_be_recovered_from_menu(self):
        self.tx.data['state']='checking'; self.tx.save()
        with patch('sys.stdin.isatty', return_value=True), patch('builtins.input', side_effect=['1','y']), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(recovery.launch(['--undo'],root=self.root),0)
        self.assertEqual(recovery.pending(self.root),[])
        self.assertEqual((self.root/'original').read_text(),'old')

    def test_other_pending_backup_keeps_recovery_instruction(self):
        (self.root/'second').write_text('old2')
        tx2 = recovery.Transaction(self.root,'model')
        tx2.apply({'second':self.root/'new'})
        tx2.data['state']='checking'; tx2.save()
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(recovery.launch(['--undo',self.tx.id,'--yes'],root=self.root),0)
        self.assertIn('Other updates still need recovery',out.getvalue())
        self.assertNotIn('You can start',out.getvalue())

    def test_failed_log_creation_does_not_claim_saved_details(self):
        out=io.StringIO()
        with patch.object(Path,'mkdir',side_effect=PermissionError('no permission')), contextlib.redirect_stdout(out):
            self.assertEqual(recovery.launch(['--undo',self.tx.id,'--yes'],root=self.root),1)
        self.assertNotIn('Details saved',out.getvalue())
        self.assertEqual((self.root/'original').read_text(),'new')


    def test_git_recovery_error_keeps_captured_diagnostic(self):
        out=io.StringIO()
        error=subprocess.CalledProcessError(128,['git','rev-parse'],output=b'fatal: corrupt repository',stderr=b'additional git diagnostic')
        with patch.object(recovery,'rollback',side_effect=error),contextlib.redirect_stdout(out):
            self.assertEqual(recovery.launch(['--undo',self.tx.id,'--yes'],root=self.root),1)
        log=next((self.root/'runtime/upgrade-logs').glob('*.log')).read_text()
        self.assertIn('fatal: corrupt repository',log)
        self.assertIn('additional git diagnostic',log)
        self.assertNotIn('fatal: corrupt repository',out.getvalue())


    def test_old_macos_backup_does_not_infer_graphics_backend(self):
        data={'component':'llama','files':[{'path':'runtime/llama.cpp/macos-arm64/llama-cli'}]}
        self.assertIn('processor / built-in graphics',recovery._undo_label(data))
        data['files'][0]['path']='runtime/llama.cpp/linux-x86_64/llama-cli'
        self.assertEqual(recovery._undo_label(data),'AI engine — processor')
