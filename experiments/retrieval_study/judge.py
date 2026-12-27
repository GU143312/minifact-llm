"""Run the already locked D/C measurement procedure on each distinct packet."""
import argparse
from contextlib import contextmanager
import os

from direct_study.common import require
from evidence_study import measure
from .core import STUDIES
from .packets import check, experiment


@contextmanager
def running():
    # A running GPU job can take hours. Never change the user's power plan or display state.
    state = None
    if os.name == 'nt':
        import ctypes
        keep = ctypes.windll.kernel32.SetThreadExecutionState
        state = keep(0x80000001)
    try:
        yield
    finally:
        if state:
            keep(0x80000000)


def apply(name, signal):
    check(name)
    with experiment(name), running():
        if signal in measure.SIGNALS:
            _, recorded = measure.run(name, signal, True)
            _, replay = measure.run(name, signal, False)
            require(replay == recorded, 'Signal replay differs')
            return recorded
        require(signal in ('seal', 'verify'), 'No such signal')
        return measure.reconstruct(name, signal == 'seal')[-1]


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('name', choices=STUDIES)
    parser.add_argument('signal', choices=[*measure.SIGNALS, 'seal', 'verify'])
    args = parser.parse_args()
    print(args.name, args.signal, apply(args.name, args.signal))
