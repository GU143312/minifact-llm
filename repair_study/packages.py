"""All optional packages live under this run. Model jobs leave their environments intact."""
from importlib.metadata import version
import sys
from .shared import RUN, need

VERSIONS={'scipy':'1.17.1','scikit-learn':'1.8.0','joblib':'1.5.3','threadpoolctl':'3.6.0',
          'beautifulsoup4':'4.14.3','soupsieve':'2.8.1','numpy':'2.4.6'}


def add():
    path=str(RUN/'deps')
    if path not in sys.path:
        sys.path.insert(0,path)
    need({n:version(n) for n in VERSIONS}==VERSIONS,'Experiment dependencies do not match')
    return VERSIONS
