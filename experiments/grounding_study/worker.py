"""Optional foreground-quality scheduling for the inference caller on AC power.

Only the current thread in this newly launched worker is concerned. The original
preference is restored on exit. No power plan, frequency, process priority, CPU
affinity, other process, model setting or library file is changed.
"""
from contextlib import contextmanager
import ctypes
import os
import runpy
import sys

# Windows SDK processthreadsapi.h: ThreadPowerThrottling, current version, execution speed.
THREAD_QOS=3
CURRENT_VERSION=1
SPEED=1


@contextmanager
def scheduling(lib,thread):
    """Only opt in when the previous policy was automatic and mains is available."""
    power=(ctypes.c_ubyte*12)()
    state=ctypes.c_ulong*3
    previous=state(CURRENT_VERSION,0,0)
    size=ctypes.sizeof(previous)
    if (not lib.GetSystemPowerStatus(power) or power[0]!=1 or power[3]!=0
            or not lib.GetThreadInformation(thread,THREAD_QOS,previous,size)
            or list(previous)!=[CURRENT_VERSION,0,0]):
        yield False
        return
    preferred=state(CURRENT_VERSION,SPEED,0)
    if not lib.SetThreadInformation(thread,THREAD_QOS,preferred,size):
        yield False
        return
    try:
        yield True
    finally:
        if not lib.SetThreadInformation(thread,THREAD_QOS,previous,size):
            raise OSError('Could not restore local scheduling preference')


@contextmanager
def local_core():
    if os.name!='nt':
        yield False
        return
    lib=ctypes.windll.kernel32
    lib.GetCurrentThread.restype=ctypes.c_void_p
    with scheduling(lib,ctypes.c_void_p(lib.GetCurrentThread())) as active:
        yield active


def launch(args):
    allowed={'measure','transport','layerwise'}
    if len(args)<2 or args[0] not in allowed:
        raise ValueError('Expected a measurement entry point')
    before=sys.argv
    with local_core() as active:
        print('Local AC thread scheduling',active,flush=True)
        try:
            sys.argv=list(args)
            runpy.run_module('grounding_study.'+args[0],run_name='__main__',alter_sys=True)
        finally:
            sys.argv=before


if __name__=='__main__':
    launch(sys.argv[1:])
