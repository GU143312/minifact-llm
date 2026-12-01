"""Regression for real raw-run artifacts located outside the repository."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from next_eval.common import read,write_new,sha
from scripts.select_pipeline_repair import select_external_run


class ExternalArtifactSelectionTests(unittest.TestCase):
    def test_external_run_path_and_hash_are_retained(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); run=root/'external.run.json'; frozen=root/'small.freeze.json'
            write_new(run,{'completed':True});write_new(frozen,{'stage':'dev'})
            metrics={'selection':{'selected_arm':None,'checks':{},'test_may_run':False,'rule':'fixture'}}
            with patch('scripts.select_pipeline_repair.summarize',return_value=metrics):
                result=select_external_run(run,frozen,root/'selection.json')
                self.assertEqual(result['run_file'],run.resolve().as_posix())
                self.assertEqual(result['run_sha256'],sha(run))
                self.assertFalse(read(root/'selection.json')['test_may_run'])
                with self.assertRaises(FileExistsError):
                    select_external_run(run,frozen,root/'selection.json')


if __name__=='__main__': unittest.main()
