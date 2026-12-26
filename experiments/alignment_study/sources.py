"""Fetch only the registered public input bytes, never execute files from a data repository."""
from argparse import ArgumentParser
from pathlib import Path
import hashlib
import subprocess

from .shared import RAW, require, sha
from . import catalog, claims, news

REPOS = (
    ('ParticleMedia/RAGTruth', news.VERSION, 'rag',
     {'dataset/' + k + '.jsonl': v for k, v in news.HASH.items()}),
    ('p-karisani/domain-adaptation-datasets-for-fact-checking', claims.RELEASE, 'domain',
     {'Snopes/' + k: v for k, v in claims.DIGESTS.items()}),
)


def exact(path, digest, data):
    require(hashlib.sha256(data).hexdigest() == digest, 'Different upstream bytes. Locate the registered release.')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)


def sources(download=False):
    for repo, revision, dest, files in REPOS:
        folder = RAW / dest
        cache = folder / '.git-data'
        cmd = ['git', '--git-dir=' + str(cache)]
        missing = [s for s in files if not (folder / s).exists()]
        if missing and download:
            if not cache.exists():
                subprocess.run(['git', 'init', '--bare', str(cache)], check=True)
            subprocess.run(cmd + ['fetch', '--no-tags', '--depth=1', f'https://github.com/{repo}.git', revision],
                           check=True)
            for key in missing:
                body = subprocess.check_output(cmd + ['show', revision + ':' + key])
                exact(folder / key, files[key], body)
        for f, h in files.items():
            require(sha(folder / f) == h, 'Upstream data changed')
    if not catalog.SNAP.exists() and download:
        import requests
        request = requests.get(catalog.URL, timeout=(15, 180))
        request.raise_for_status()
        exact(catalog.SNAP, catalog.DIGEST, request.content)
    require(sha(catalog.SNAP) == catalog.DIGEST, 'Eurostat release mismatch')
    return dict(summaries=news.HASH, claims=claims.DIGESTS, statistical_table=catalog.DIGEST)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--download', action='store_true')
    print(sources(cli.parse_args().download))
