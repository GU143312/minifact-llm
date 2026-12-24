"""Shared paths and exact artifact boundaries."""
from direct_study.common import HOME, ROOT, object_sha, require, sha
from direct_study.boundary import bind, stamp

NAME = 'retrieval_20261215'
DATA = HOME / 'datasets' / NAME
RUN = HOME / 'experiments' / NAME
OUT = ROOT / 'reports' / NAME
PREP = RUN / 'prepared'
STUDIES = ('quantity', 'climate')
DESIGN = 'docs/RETRIEVAL_DESIGN.md'
SOURCES = {
    'final_english_corpus.json': 'd3b140cb1210835ed08b13637ad249758d14448a03cf6b888fc1e3bc2978397f',
    'corpus_evidence_unified.json': 'f7234c06af05eb3c04106047fed381d7d78fff5855c90e57b488d670191b8a48',
    'climate-fever-dataset-r1.jsonl': '8a4b9032d861be482ffb49dddfd283ffa6089e654f1e968040011882c5eb6e0b',
}
MODELS = {
    'bge': ('BAAI/bge-small-en-v1.5', '5c38ec7c405ec4b44b94cc5a9bb96e735b38267a'),
    'mini': ('cross-encoder/ms-marco-MiniLM-L6-v2', '233902d25c440f23af6f7d6e94d2946bac0bee0a'),
}
WEIGHTS = {
    "bge/config.json": "094f8e891b932f2000c92cfc663bac4c62069f5d8af5b5278c4306aef3084750",
    "bge/model.safetensors": "3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad",
    "bge/special_tokens_map.json": "b6d346be366a7d1d48332dbc9fdf3bf8960b5d879522b7799ddba59e76237ee3",
    "bge/tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    "bge/tokenizer_config.json": "9261e7d79b44c8195c1cada2b453e55b00aeb81e907a6664974b4d7776172ab3",
    "bge/vocab.txt": "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3",
    "mini/config.json": "380e02c93f431831be65d99a4e7e5f67c133985bf2e77d9d4eba46847190bacc",
    "mini/model.safetensors": "821d1aa69520101d6e0737f78a042ae25b19e5cb9160701909d10434f4aeb0ae",
    "mini/special_tokens_map.json": "3c3507f36dff57bce437223db3b3081d1e2b52ec3e56ee55438193ecb2c94dd6",
    "mini/tokenizer.json": "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    "mini/tokenizer_config.json": "a5c2e5a7b1a29a0702cd28c08a399b5ecc110c263009d17f7e3b415f25905fd8",
    "mini/vocab.txt": "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3"
}


def verify_files(manifest):
    for name, digest in manifest.items():
        require(sha(DATA / name) == digest, 'File changed: ' + name)


def code(*modules):
    return bind([DESIGN] + ['retrieval_study/' + f + '.py' for f in ('__init__', 'core', *modules)])


def token(*args):
    return object_sha(['retrieval-1', *args])[:18]


def lock(folder, spec, paths, create=False):
    return stamp(folder / 'lock.json', dict(spec=spec, files={p: sha(folder / p) for p in paths}), create)
