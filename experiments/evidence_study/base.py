"""Locations and common dependencies for the next study. Large files remain local."""
from direct_study.common import BASE, ROOT
from qa_study.base import HERE as QA
from transfer_study.base import HERE as TRANSFER

HERE = BASE.parent/'evidence_20261214'
PUBLIC = ROOT/'reports/evidence_20261214'
ROOT_CODE = ROOT/'evidence_study'
FORMS = HERE/'review'
CASES = HERE/'audit'
RUN = HERE/'quantities'
