import re
from pathlib import Path
p=Path('app/main.py');t=p.read_text(encoding='utf-8');imp='from app.domains.compute.api import router as compute_router';inc='app.include_router(compute_router)'
if imp not in t:
    m=list(re.finditer(r'^from app\.domains\..+$',t,re.M));pos=m[-1].end() if m else re.search(r'^app\s*=\s*FastAPI',t,re.M).start();t=t[:pos]+'\n'+imp+t[pos:]
if inc not in t:
    m=list(re.finditer(r'^app\.include_router\(.+\)$',t,re.M));
    if not m: raise RuntimeError('No include_router anchor in app/main.py')
    pos=m[-1].end();t=t[:pos]+'\n'+inc+t[pos:]
p.write_text(t,encoding='utf-8',newline='\n')
mig=Path('app/migrations/versions/0011_phase10_compute.py');mt=mig.read_text(encoding='utf-8');cands=sorted(Path('app/migrations/versions').glob('*phase9*.py'))
if not cands: raise RuntimeError('Phase 9 migration not found')
s=cands[-1].read_text(encoding='utf-8');r=re.search(r'^revision\s*=\s*["\']([^"\']+)["\']',s,re.M)
if not r: raise RuntimeError('Phase 9 revision not readable')
head=r.group(1);mt=re.sub(r"^down_revision\s*=\s*['\"][^'\"]+['\"]",f"down_revision='{head}'",mt,flags=re.M);mt=re.sub(r'^Revises:\s*.+$',f'Revises: {head}',mt,flags=re.M);mig.write_text(mt,encoding='utf-8',newline='\n');print('PHASE10_INSTALL=PASS')
