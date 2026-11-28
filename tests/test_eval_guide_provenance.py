"""Eval identity must include the original guide inputs, not just validators."""
import tempfile
from pathlib import Path
import unittest
from tests.evals.emergency_advice import inspect_local


class GuideProvenanceTests(unittest.TestCase):
    def test_binds_all_shipped_guide_languages_without_private_extras(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            expected=['app/engine.py','app/data/guidance.json','config/zims.json']
            expected += [f'knowledge/{lang}/01-water.md' for lang in ('en','pt','es')]
            for name in expected+['knowledge/extra/private.md','knowledge/en/cache.tmp']:
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(name)
            self.assertEqual(set(inspect_local.provenance_files(root)),{root/p for p in expected})
