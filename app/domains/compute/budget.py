from dataclasses import dataclass


class ComputeBudgetExceeded(RuntimeError): pass
@dataclass(slots=True)
class ComputeBudget:
    scope:str; limit:float; used:float=0.0
    def reserve(self,cost:float)->None:
        if self.used+cost>self.limit: raise ComputeBudgetExceeded(f'{self.used+cost}>{self.limit}')
        self.used+=cost
