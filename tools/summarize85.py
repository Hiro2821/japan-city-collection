"""Run from repository root. Use the prototype's raw JS threshold and sample count."""
import gzip
import json
import statistics
from pathlib import Path

root = Path('review85/repeat')
rows = []
for name in ['1','2','3','4','5','no-capture']:
    path = root / name
    if not path.exists():
        continue
    report = json.loads((path/'report.json').read_text())
    d = report['diagnostics']
    assert 'SwiftShader' in report['renderer'] and not report['errors']
    assert all(s['width'] >= 390 and s['height'] >= 844 for s in report['samples'])
    ticks = report['ticks']
    draws = [i for i,t in enumerate(ticks) if t[3]]
    pairs = list(zip(draws,draws[1:]))
    cut = len(pairs)-d['samples']
    events = report['events']
    captures = [(a[2],b[2]) for a,b in zip(events,events[1:]) if a[0]=='capture']
    gaps = []
    for k,(i,j) in enumerate(pairs):
        a,b = ticks[i],ticks[j]
        dt = b[0]-a[0]
        if dt <= 100:
            continue
        gaps.append(dict(phase='startup' if k<cut else 'steady',ms=round(dt,5),
            start=a[1],wallMs=round(b[1]-a[1],2),skips=j-i-1,
            overlap=name!='no-capture' and any(a[1]<end and b[1]>start for start,end in captures),
            maxCallbackMs=round(max(t[2]-t[1] for t in ticks[i:j]),2)))
    steady = [g for g in gaps if g['phase']=='steady']
    assert len(steady)==d['stallsOver100ms'] and len(gaps)-len(steady)==d['startupStalls']
    with gzip.open(path/'startup.json.gz') as f:
        trace = json.load(f)['traceEvents']
    wait = max((e.get('dur',0) for e in trace if 'WaitForGetOffset' in e['name']),default=0)
    row = {key:d[key] for key in ['loadMs','startupMaxMs','startupStalls','samples','avgFPS','low1FPS','stallsOver100ms']}
    row.update(maxMs=round(max(ticks[j][0]-ticks[i][0] for i,j in pairs[cut:]),2),
               skips=sum(g['skips']>0 for g in steady),capture=sum(g['overlap'] for g in steady),
               waitMs=round(wait/1000,2))
    print(name,*row.values())
    if name!='no-capture':
        rows.append(row)
    (path/'gaps.json').write_text(json.dumps(gaps,indent=2)+'\n')
assert len(rows)==5
for key in rows[0]:
    values = [r[key] for r in rows]
    print(key,*(round(f(values),2) for f in (statistics.mean,statistics.pstdev,min,max,sum)))
