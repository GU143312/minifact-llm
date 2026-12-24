"""Route the previous search and model executors to this isolated experiment only.

Single-process context, serial, scoped assignments restored even after exceptions.
No setting of the prior frozen heads, original model files or postings is changed.
"""
from contextlib import contextmanager
from record_study import (search, passages, inputs, pairs, select, signals, reader,
                          baseline, local_baseline)
from . import sample
from .shared import GROUPS, RUN, need


@contextmanager
def workspace():
    need(inputs.PACK!=RUN/'inputs','Do not nest the route')
    new=RUN/'runs'
    changes=[
        (search,'get',sample.get),(search,'SIZES',GROUPS),(passages,'SIZES',GROUPS),
        (search,'RESULT',RUN/'retrieval'),(passages,'RESULT',RUN/'retrieval'),
        (inputs,'PACK',RUN/'inputs'),(inputs,'get',sample.get),
        (select,'BLOCK',RUN/'chosen'),(signals,'SPLITS',GROUPS),
        (local_baseline,'RUN',RUN),(baseline,'RUN',RUN),
        *((x,'OUTPUT',new) for x in (inputs,pairs,reader,signals,baseline))]
    previous=[(m,k,getattr(m,k)) for m,k,_ in changes]
    try:
        for module,name,value in changes:
            setattr(module,name,value)
        yield
    finally:
        for module,name,value in reversed(previous):
            setattr(module,name,value)
