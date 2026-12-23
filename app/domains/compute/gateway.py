class ProviderFailure(RuntimeError): pass
class ModelGateway:
    def __init__(self): self.handlers={}
    def register_provider(self,p,h): self.handlers[p]=h
    def generate(self,models,prompt):
        errors=[]
        for m in models:
            h=self.handlers.get(m.provider)
            if not h: errors.append(m.provider); continue
            try:return h(m,prompt),m.model_id
            except (RuntimeError, ValueError, OSError) as exc: errors.append(f'{m.model_id}:{type(exc).__name__}')
        raise ProviderFailure(';'.join(errors))
