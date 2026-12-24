"""Model outputs only. All code paths use the same feature order and decision functions."""
import math
import numpy as np

from direct_study.common import U, read, require
from direct_study.features import Bank, direct, margins
from direct_study.learner import predict,decide as old_decide
from direct_study.readings import decode_vector
from transfer_study.base import PREVIOUS, ORIGINAL, CURRENT, before
from transfer_study.readers import records
from transfer_study.rules import PLANS,decide


class Matrix:
    def __init__(self,rows):
        self.ids = [r['id'] for r in rows]
        self.values,self.hidden = {},{}
        require(len(self.ids)>0 and len(self.ids)==len(set(self.ids)), 'Nonunique matrix ids')

    def extend(self,stage,names,rows,lock):
        require(list(self.ids)==[r['id'] for r in rows], 'Matrix order drift')
        width = read(PREVIOUS/'dev/Q4/session.json')['hidden_size']
        for name in names:
            require(name not in self.values, 'Duplicate reader')
            values,hidden = [],[]
            for entry in records(stage,name,rows,lock):
                hidden.append(decode_vector(entry['hidden_f32'],width))
                values.append(dict(scores=margins(entry['lp']),pred=direct(entry['lp']),calls=1,
                                   tokens=len(entry['ids']),seconds=entry['seconds']))
            require(len(values)==len(rows),'Incomplete measurements')
            self.hidden[name]=np.asarray(hidden,dtype='float64')
            self.values[name]=values

    def blocks(self,group):
        views = PLANS[group]
        dense = [np.asarray([x['scores'] for x in self.values[s]],dtype='float64') for s in (*views,'NLI')]
        require(all(len(x)==len(self.ids) for x in dense),'Feature count changed')
        return {'scores':np.hstack(dense),**{s:self.hidden[s] for s in views}}

    def verdict(self,name):
        return [r['pred'] for r in self.values[name]]

    def answers(self):
        return (self.verdict('D'),*[self.verdict(q) if q in self.values else [U]*len(self.ids)
                                    for q in CURRENT])

    def expense(self,names,i):
        return dict(calls=sum(self.values[k][i]['calls'] for k in names),
                    tokens=sum(self.values[k][i]['tokens'] for k in names),
                    seconds=math.fsum(self.values[k][i]['seconds'] for k in names))

    def frozen(self,previous):
        plan = previous['plan']['decision']
        z = predict(self.blocks('old'),previous['model'])
        return old_decide(z,self.verdict('D'),plan['policy'],plan['lower'],plan['upper']),z

    def challenger(self,lock):
        require(set(lock['needs'])<=set(self.values),'Reader missing from the frozen method')
        z = predict(self.blocks(lock['group']),lock['model'])
        return decide(z,*self.answers(),**lock['decision']),z


def development(stage):
    lock,rows = before(stage)
    base = Bank(stage,['D',*ORIGINAL,'NLI'],ORIGINAL)
    result = Matrix(rows)
    require(result.ids==base.ids,'Original dev id drift')
    result.values,result.hidden=base.values,base.hidden
    result.extend(stage,CURRENT,rows,lock)
    return result
