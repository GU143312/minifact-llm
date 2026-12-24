import unittest
from relation_format_v2 import CHECKS, TokenGrammar, parse_wire


class Characters:
    def encode(self, text, add_special_tokens=False):
        return list(text.encode())

    def decode(self, ids):
        return bytes(ids).decode()


class ShortTokens(Characters):
    # Keep a multi-token shared prefix for E1 and E10.
    def encode(self, text, add_special_tokens=False):
        return list(text.encode()) if text.startswith('E') else [200+WORDS.index(text)]

    def decode(self, ids):
        return WORDS[ids[0]-200] if ids[0] >= 200 else bytes(ids).decode()


WORDS = [s+'\n' for s in ('supports','contradicts','unresolved','NONE',*CHECKS)]


class WireTests(unittest.TestCase):
    def test_prefix_branches_and_end(self):
        tok = ShortTokens()
        ids = ('E1','E10','E2')
        grammar = TokenGrammar(tok, ids, 999)
        fields = ['contradicts','E10','E1','NONE','NONE',*CHECKS,'uncertain']
        wire = ''.join(f+'\n' for f in fields)
        tokens = [t for f in fields for t in tok.encode(f+'\n')]
        grammar.verify(tokens+[999])
        self.assertEqual(parse_wire(wire,True,ids)['evidence_ids'], ['E10','E1'])
        self.assertEqual(grammar.allowed(tokens), [999])
        with self.assertRaises(ValueError):
            grammar.verify(tokens)
        self.assertIsNone(parse_wire(wire,False,ids))

    def test_duplicate_unknown_ids_padding_and_invalid_checks(self):
        fields = ['supports','E1','NONE','NONE','NONE',*['aligned']*6]
        for index, replacement in [(2,'E1'),(1,'E3'),(4,'E2'),(9,'pending'),(0,'D')]:
            changed = fields.copy()
            changed[index] = replacement
            self.assertIsNone(parse_wire('\n'.join(changed)+'\n',True,('E1','E2')))
        self.assertIsNone(parse_wire('\n'.join(fields),True,('E1','E2')))
