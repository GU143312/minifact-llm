"""Keep legacy 3B transient files in this run, without changing config or weight lookup."""
from argparse import ArgumentParser
from contextlib import contextmanager
from . import baseline
from .core import RUN,code,need,stamp


@contextmanager
def local_scratch():
    import model_format_bf16_runtime as legacy
    import model_format_runtime as snapshots
    before=legacy.RUNTIME
    cache=snapshots.CACHE
    try:
        legacy.RUNTIME=RUN
        need(snapshots.CACHE==cache and snapshots.RUNTIME==before,'Unexpected cache reroute')
        tmp=RUN/'tmp/model_format_bf16_20261202'
        tmp.mkdir(parents=True,exist_ok=True)
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(dir=tmp) as _:
            pass
        yield
    finally:
        legacy.RUNTIME=before


def launch(name,create):
    path=RUN/'execution'/('scratch_'+name+'.json')
    spec=dict(code=code('local_baseline.py','baseline.py','./model_format_bf16_runtime.py',
         './model_format_runtime.py','./runtime_sdpa_math.py'),scope='temporary root only',panel=name)
    stamp(path,spec,create)
    if create:
        with local_scratch():
            return baseline.run(name)
    return baseline.collect(name)[1]


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name')
    p.add_argument('mode',choices=('run','verify'))
    a=p.parse_args()
    print(launch(a.name,a.mode=='run'))
