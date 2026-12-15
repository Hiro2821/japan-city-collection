"""Run with Blender Python: blender -b --python-exit-code 1 -P prerender/inspect_render.py -- output"""
import bpy, sys, json, math
from pathlib import Path
from array import array
args=sys.argv[sys.argv.index('--')+1:]
root=Path(args[0])
expected_count=int(args[1]) if len(args)>1 else None
manifest=root/'frames/manifest.json'
if manifest.exists():
    names=json.loads(manifest.read_text())['frames']
    assert 2<=len(names)<=60 and len(set(names))==len(names)
    if expected_count is not None: assert len(names)==expected_count, (len(names),expected_count)
    assert all(n==f'frame-{i:04d}.webp' for i,n in enumerate(names))
    paths=[root/'frames'/n for n in names]
else:
    assert expected_count is None, 'Expected sequence manifest is missing'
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
# Poster is independently checked: the sequence alone cannot prove fallback works.
poster=root/'tokyo.png'
assert poster.is_file() and 0<poster.stat().st_size<=2_500_000, 'Poster size budget'
im=bpy.data.images.load(str(poster.resolve()),check_existing=False)
try:
    assert tuple(im.size)==(540,960), 'Poster resolution mismatch'
finally:
    bpy.data.images.remove(im)
total=sum(r['bytes'] for r in report)
if manifest.exists():
    assert len(report)==len(names)
    assert total<=1_500_000, 'Prototype sequence exceeds 1.5 MB'
result=dict(images=report,transitions=transitions,total_bytes=total,poster_bytes=poster.stat().st_size,normal_scroll_image_bytes=total,first_webp_bytes=report[0]['bytes'] if manifest.exists() else None,emergency_png_bytes=poster.stat().st_size,delivery_image_bytes=total+poster.stat().st_size if manifest.exists() else total)
camera_file=root/'camera-report.json'
if camera_file.is_file():
    camera=json.loads(camera_file.read_text())
    assert camera['passed'] is True
    assert camera['sample_count']==len(camera['camera_positions'])==31
    assert camera['tested_sightlines']==2*camera['sample_count']
    assert not camera['clearance_hits'] and not camera['blocked_sightlines']
    assert all(len(p)==3 and all(math.isfinite(v) for v in p) for p in camera['camera_positions'])
    result['camera_geometry']={'sample_count':camera['sample_count'],'tested_sightlines':camera['tested_sightlines'],'clearance_hits':len(camera['clearance_hits']),'blocked_sightlines':len(camera['blocked_sightlines']),'passed':True}
(root/'quality-report.json').write_text(json.dumps(result,indent=2))
print('Image integrity checks passed')
