"""Run with Blender Python: blender -b --python-exit-code 1 -P prerender/inspect_render.py -- output"""
import bpy, sys, json, math
from pathlib import Path
from array import array
root=Path(sys.argv[sys.argv.index('--')+1])
manifest=root/'frames/manifest.json'
if manifest.exists():
    names=json.loads(manifest.read_text())['frames']
    assert 2<=len(names)<=60 and len(set(names))==len(names)
    assert all(n==f'frame-{i:04d}.webp' for i,n in enumerate(names))
    paths=[root/'frames'/n for n in names]
else:
    paths=[root/'tokyo.png']
report=[]
previous=None
transitions=[]
for path in paths:
    assert path.is_file() and path.stat().st_size>0, str(path)
    im=bpy.data.images.load(str(path.resolve()),check_existing=False)
    try:
        w,h=im.size
        assert (w,h)==(540,960), (w,h)
        pixels=array('f',[0])*len(im.pixels)
        im.pixels.foreach_get(pixels)
        values=[.2126*pixels[i]+.7152*pixels[i+1]+.0722*pixels[i+2] for i in range(0,len(pixels),64)]
        assert values and all(math.isfinite(v) for v in values)
        mean=sum(values)/len(values)
        variance=sum((v-mean)**2 for v in values)/len(values)
        assert variance>1e-6, 'Blank or uniform image'
        if previous is not None:
            delta=sum(abs(a-b) for a,b in zip(values,previous))/len(values)
            assert delta>1e-5, 'Duplicate or effectively static consecutive frames'
            transitions.append(dict(to=path.name,mean_absolute_luminance_change=delta))
        previous=values
        report.append(dict(file=path.name,width=w,height=h,bytes=path.stat().st_size,mean_luminance=mean,luminance_variance=variance))
    finally:
        bpy.data.images.remove(im)
(root/'quality-report.json').write_text(json.dumps(dict(images=report,transitions=transitions,total_bytes=sum(r['bytes'] for r in report)),indent=2))
print('Image integrity checks passed')
