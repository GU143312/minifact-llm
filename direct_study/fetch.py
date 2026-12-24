"""Reproduce the fixed author releases without importing or executing remote code."""
import argparse
import base64
import hashlib

from direct_study.common import RAW, ROOT, require, read, sha

LIAR_ZIP_SHA = '611c1addad919743dde15822b87a60bfb760d8f85597f25289e34621800654c7'
SOURCE = ROOT / 'direct_study/sources.json'


def check_blob(data, record):
    git = hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()
    require(len(data) == record['bytes'] and git == record['sha1']
            and hashlib.sha256(data).hexdigest() == record['sha256'], 'Incorrect author file')


def authors(download=False):
    for folder, ref in read(SOURCE).items():
        repo = ref['repo']
        for record in ref['files']:
            path = RAW / folder / record['name']
            if download and not path.exists():
                import requests
                url = f'https://api.github.com/repos/{repo}/git/blobs/{record["sha1"]}'
                response = requests.get(url, headers={'Accept': 'application/vnd.github.raw+json'},
                                        timeout=(15, 150))
                response.raise_for_status()
                body = response.content
                if len(body) != record['bytes']:
                    body = base64.b64decode(response.json()['content'])
                check_blob(body, record)
                path.parent.mkdir(exist_ok=True, parents=True)
                with path.open('xb') as f:
                    f.write(body)
            check_blob(path.read_bytes(), record)
    original = RAW.parent / 'liar/liar_dataset.zip'
    require(sha(original) == LIAR_ZIP_SHA, 'Original LIAR bytes changed')
    return original


def model_files(spec, download=False):
    from direct_study.common import HOME
    folder = HOME / 'hf-cache' / ('models--' + spec['repo_id'].replace('/', '--')) / 'snapshots' / spec['revision']
    if download:
        from huggingface_hub import snapshot_download
        snapshot_download(spec['repo_id'], revision=spec['revision'], cache_dir=HOME / 'hf-cache',
                          allow_patterns=[f['name'] for f in spec['files']], token=False, max_workers=2)
    from scripts.prepare_nli_models import verify
    checks = verify(folder, spec)
    # Retain the checks explicitly even under python -O.
    require(all(checks[f['name']] == {'bytes': f['size'], 'digest': f['sha256'] or f['git_blob_id']}
                for f in spec['files']), 'Pinned model changed')
    return folder


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--download', action='store_true')
    p.add_argument('--model')
    opts = p.parse_args()
    if opts.model:
        print(model_files(read(opts.model), opts.download))
    else:
        print(authors(opts.download))
