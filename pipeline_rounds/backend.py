"""Version dispatch and exact control-flow replay without changing frozen backends."""
import copy
import importlib
import json
from benchmark_eval.backend import RepairBackend, CAPS
from next_eval.common import require


class AdjustmentBackend(RepairBackend):
    def __init__(self, base=None, adjustment=1):
        super().__init__(base)
        require(adjustment in (1,2),'Only two adjustment rounds allowed')
        self.policy=importlib.import_module(f'pipeline_rounds.round{adjustment}')

    def run(self,row,arm):
        require(arm in ('D','F','P1','P2'),'Unexpected arm')
        if arm in ('D','F'):
            return super().run(row,arm)
        return self.policy.run(self,row,arm)


class ReplayAdjustmentBackend(AdjustmentBackend):
    def __init__(self,result,adjustment):
        super().__init__(adjustment=adjustment)
        self.result,self.position=result,0

    def generate(self,system,request,role):
        require(self.position<len(self.result['calls']),'Missing call')
        call=self.result['calls'][self.position]
        self.position+=1
        expected=[{'role':'system','content':system},
                  {'role':'user','content':json.dumps(request,ensure_ascii=False)}]
        require(call['role']==role and call['generation']['messages']==expected,'Prompt/order mismatch')
        require(call['generation']['generation_params']['max_new_tokens']==CAPS[role],'Cap changed')
        return copy.deepcopy(call['generation'])

    def check(self,row,arm):
        expected=self.run(row,arm)
        require(self.position==len(self.result['calls']),'Extra calls')
        require(all(expected[k]==self.result[k] for k in expected),'Control-flow mismatch')
