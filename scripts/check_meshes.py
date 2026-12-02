from pathlib import Path
from collections import Counter,defaultdict,deque
import json
root=Path(__file__).resolve().parents[1]
results=[]
for p in sorted((root/'CAD/exports').glob('*.stl')):
    vertices=[]
    for line in p.read_text().splitlines():
        fields=line.strip().split()
        if fields and fields[0]=='vertex':vertices.append(tuple(map(float,fields[1:])))
    assert len(vertices)%3==0 and vertices,p
    edges=Counter();graph=defaultdict(set)
    for k in range(0,len(vertices),3):
        a,b,c=vertices[k:k+3]
        for u,v in [(a,b),(b,c),(c,a)]:
            edges[tuple(sorted((u,v)))]+=1;graph[u].add(v);graph[v].add(u)
    bad=sum(n!=2 for n in edges.values())
    unseen=set(graph);components=0
    while unseen:
        components+=1;q=[unseen.pop()]
        while q:
            u=q.pop()
            for v in graph[u]:
                if v in unseen:unseen.remove(v);q.append(v)
    bounds=[[min(v[i] for v in vertices),max(v[i] for v in vertices)] for i in range(3)]
    results.append(dict(part=p.stem,triangles=len(vertices)//3,non_two_face_edges=bad,components=components,bounds_mm=bounds))
    print(p.stem,'triangles',len(vertices)//3,'bad edges',bad,'components',components)
(root/'docs/mesh_validation.json').write_text(json.dumps(results,indent=2),encoding='utf8')
assert all(r['non_two_face_edges']==0 and r['components']==1 for r in results), 'See mesh_validation.json'
