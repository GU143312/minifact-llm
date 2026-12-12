"""Guard the symmetric amendment against accidental corpus or precision drift."""
import copy
import unittest
from unittest.mock import patch
from scripts import model_format_bf16 as amended


class AmendmentTests(unittest.TestCase):
    def plan(self,parent):
        with patch.object(amended,'sha',return_value='digest'),patch.object(amended,'amendment_sources',return_value={'file':'hash'}):
            return amended.amended_plan(parent)

    def test_both_precisions_change_without_mutating_inputs_or_parent(self):
        parent={'version':'old','created_at_utc':'oldtime','models':{
            '3b':{'dtype':'float16','model_revision':'small','seed':42},
            '7b':{'dtype':'float16','model_revision':'large','seed':42}},
            'inputs':[{'text':'Frozen'}],'prompts':{'letters':'Frozen prompt'},
            'expectations':[{'relation':'supports'}],'screening':{'each_class_correct':10},
            'sources':{'old':'hash'},'placement':{}}
        before=copy.deepcopy(parent);result=self.plan(parent)
        self.assertEqual(parent,before)
        self.assertNotIn('created_at_utc',result)
        for model in ('3b','7b'):
            self.assertEqual(result['models'][model],{**parent['models'][model],'dtype':'bfloat16'})
        for key in ('inputs','prompts','expectations','screening','sources'):
            self.assertEqual(result[key],parent[key])

    def test_validate_rejects_modified_corpus_or_one_sided_precision(self):
        parent={'models':{'3b':{'dtype':'float16'},'7b':{'dtype':'float16'}},
                'sources':{'old':'hash'},'previous_manifest_sha256':'digest','inputs':[{'text':'Frozen'}]}
        expected=self.plan(parent)
        for mutation in ('input','precision','source'):
            altered=copy.deepcopy(expected)
            if mutation=='input':altered['inputs'][0]['text']='Changed'
            elif mutation=='precision':altered['models']['3b']['dtype']='float16'
            else:altered['amendment_sources']['file']='Changed'
            with patch.object(amended,'read',side_effect=[altered,parent]),patch.object(amended.original,'sources',return_value=parent['sources']),patch.object(amended,'sha',return_value='digest'),patch.object(amended,'amended_plan',return_value=expected):
                with self.assertRaises(ValueError):amended.validate(amended.PARENT)


if __name__=='__main__':unittest.main()
