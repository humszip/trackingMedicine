"""Numerical/manifest checks; does not claim physical validation."""
from pathlib import Path
import math,json,re
root=Path(__file__).resolve().parents[1]
out=root/'docs'/'figures';out.mkdir(exist_ok=True)
targets=[round(k*3200/7) for k in range(7)]
errors=[targets[k]*360/3200-k*360/7 for k in range(7)]
area=math.pi*(87.6**2-20**2)/7-2*(87.6-20)
assert targets==[0,457,914,1371,1829,2286,2743]
assert max(map(abs,errors))<0.05
assert 153-(137+15)==1
assert 2*300*math.tan(math.radians(41/2))>180
assert (360/7-38)/2>6
assert (96-20)==76
assert 90-42>86*math.sin(math.radians(19)) # open shutter clears whole port
# Basic bracket-aware check after stripping comments/strings; OpenSCAD compilation is separate.
for p in (root/'CAD').glob('*.scad'):
    s=re.sub(r'//[^\n]*','',p.read_text(encoding='utf8'))
    s=re.sub(r'"[^"\n]*"','""',s)
    stack=[];pairs={')':'(',']':'[','}':'{'}
    for c in s:
        if c in '([{': stack.append(c)
        if c in ')]}': assert stack and stack.pop()==pairs[c],p
    assert not stack,p
missing=[]
for p in root.rglob('*.md'):
    if '.tools' in p.parts:continue
    for link in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf8')):
        if '://' in link or link.startswith('#'):continue
        if not (p.parent/link.split('#')[0]).exists():missing.append((str(p),link))
# validation.md created after these checks, allow initial run
missing=[x for x in missing if x[1]!='docs/validation.md']
assert not missing,missing
bom=(root/'docs/bom.md').read_text(encoding='utf8')
amounts=re.findall(r'\|([\d,]+)~([\d,]+)\|',bom)
lo=sum(int(a.replace(',','')) for a,b in amounts)
hi=sum(int(b.replace(',','')) for a,b in amounts)
report=dict(target_pulses=targets,max_quantization_error_deg=max(map(abs,errors)),
 area_cm2=area/100,volume_ml=area*12/1000,vertical_fov_mm=2*300*math.tan(math.radians(20.5)),
 bom_min_krw=lo,bom_max_krw=hi,budget_with_20pct=[round(lo*1.2),round(hi*1.2)],
 assertions='PASS; physical behavior untested')
(root/'docs/design_checks.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report,indent=2))
