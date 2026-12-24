"""Apply the registered secondary scoring with the original claim-only extraction."""
import argparse
from .choice import MODEL, launch, running, run
from .enriched import register
from .intervention import register as removal


def score(gpu=False):
    register()
    removal()
    def batch(live):
        for tag, source in [('enriched', 'news'), ('masked', 'dev'), ('twins', 'twins')]:
            run(tag, 'rotation', source, live)
    if gpu:
        with running(), launch(MODEL) as live:
            batch(live)
    else:
        batch(None)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('mode', choices=['gpu', 'verify'])
    score(cli.parse_args().mode == 'gpu')
