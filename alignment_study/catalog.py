"""Typed public observations with a reversible pointer to the JSON-stat response."""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
import re

from .shared import RAW, read, require, sha

URL = ('https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/'
       'demo_r_gind3?lang=en&sinceTimePeriod=2019&untilTimePeriod=2024')
DIGEST = '415c946639145f7b88ae95f9c8fc3a7ae2e631f7353d18b71b22fc2369e87f92'
SNAP = RAW / 'demo_r_gind3.json'
KINDS = {'LBIRTH': ('Live births', 'count'), 'DEATH': ('Deaths', 'count'),
         'GBIRTHRT': ('Live births', 'per 1,000 people'), 'GDEATHRT': ('Deaths', 'per 1,000 people')}
YEARS = (2019, 2020, 2021, 2022, 2023)


def number(n):
    return format(Decimal(n).normalize(), 'f')


@dataclass(frozen=True)
class Row:
    area: str
    name: str
    year: int
    series: str
    value: Decimal
    offset: int

    @property
    def key(self):
        return self.area, self.year, self.series

    def prose(self):
        subject, unit = KINDS[self.series]
        return (f'Eurostat demo_r_gind3 | {self.name} [{self.area}] | {self.year} | '
                f'{subject} | {number(self.value)} | {unit}')


class Catalog:
    def __init__(self, data):
        require(data['source'] == 'ESTAT' and data['id'] == ['freq', 'indic_de', 'geo', 'time']
                and data['size'] == [1, 11, 2133, 6] and data['updated'] == '2026-07-21T23:00:00+0200',
                'Wrong Eurostat snapshot')
        self.names = data['dimension']['geo']['category']['label']
        self.index = {}
        self.eligible = []
        names = Counter(v.casefold() for v in self.names.values())
        dim = [data['dimension'][t]['category']['index'] for t in data['id']]
        require(dim[0] == {'A': 0}, 'Wrong frequency')
        for k, v in self.names.items():
            if len(k) != 5 or names[v.casefold()] != 1 or not re.fullmatch(r"[A-Za-zÀ-ž .’'\-]+", v):
                continue
            for year in YEARS:
                for series in KINDS:
                    idx = ((dim[1][series] * len(dim[2]) + dim[2][k]) * len(dim[3]) + dim[3][str(year)])
                    x = data['value'].get(str(idx))
                    if str(idx) in data['status'] or not x or x < 0:
                        continue
                    r = Row(k, v, year, series, Decimal(str(x)), idx)
                    self.index[r.key] = r
            if all((k, y, s) in self.index for y in YEARS for s in KINDS):
                self.eligible.append(k)
        self.names = {g: self.names[g] for g in {k[0] for k in self.index}}


@lru_cache(maxsize=1)
def catalog():
    require(sha(SNAP) == DIGEST, 'Expected the registered Eurostat release')
    return Catalog(read(SNAP))
