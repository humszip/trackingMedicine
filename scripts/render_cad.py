from pathlib import Path
import subprocess,concurrent.futures,json
root=Path(__file__).resolve().parents[1]
bins=list((root/'.tools').rglob('openscad.com'))
if not bins:raise SystemExit('OpenSCAD unavailable; install it or set local portable tool path.')
exe=str(bins[0]);out=root/'CAD'/'exports';out.mkdir(exist_ok=True)
parts=[p for p in (root/'CAD').glob('*.scad') if p.stem not in ['params','parts','assembly','assembly_cutaway']]
def run(p):
    r=subprocess.run([exe,'-o',str(out/(p.stem+'.stl')),str(p)],capture_output=True,text=True,timeout=180)
    return dict(part=p.stem,exit_code=r.returncode,stderr=r.stderr,bytes=(out/(p.stem+'.stl')).stat().st_size if (out/(p.stem+'.stl')).exists() else 0)
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(run,parts))
(root/'docs/cad_validation.json').write_text(json.dumps(results,indent=2),encoding='utf8')
for r in results: print(r['part'],r['exit_code'],r['bytes'],'WARNING' if 'WARNING' in r['stderr'] else '')
assert all(r['exit_code']==0 and r['bytes']>100 for r in results)
# Assembly preview is separate from STL/geometry validation.
r=subprocess.run([exe,'-o',str(root/'docs/figures/cad_assembly.png'),'--imgsize=1400,1100','--viewall','--autocenter','--projection=o',str(root/'CAD/assembly.scad')],capture_output=True,text=True,timeout=120)
(root/'docs/cad_preview_log.txt').write_text(r.stdout+r.stderr,encoding='utf8')
print('preview',r.returncode)
for name in ['assembly_cutaway','tray']:
    r=subprocess.run([exe,'-o',str(root/'docs/figures'/('cad_'+name+'.png')),'--imgsize=1200,1000','--viewall','--autocenter','--projection=o',str(root/'CAD'/(name+'.scad'))],capture_output=True,text=True,timeout=120)
    print(name,'preview',r.returncode)
