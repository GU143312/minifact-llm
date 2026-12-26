"""Study locations. The measurement library binds each stage to a distinct directory."""
from direct_study.common import ROOT
from transfer_study.base import HERE as RUNS

STAGE = 'qa_20261214'
HERE = RUNS/STAGE
DATA = HERE/'data'
REPORT = ROOT/'reports'/STAGE
DEV = HERE/'development'
REVIEW = HERE/'review'
OLD = ('D','NLI','Q4','R4')
