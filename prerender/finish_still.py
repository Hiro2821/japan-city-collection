"""Opt-in display-space still comparison/finishing on CPU; Pillow + NumPy.
A modest joint bilateral filter is a fallback for builds without OIDN, not a
ray-tracing denoiser. It must be reviewed for loss of fine tower detail.
"""
from pathlib import Path
from PIL import Image
import numpy as np
import json,sys,time,hashlib,re

low,high,dest=map(Path,sys.argv[1:4])
dest.mkdir(parents=True,exist_ok=True)
def read(path):
    return np.asarray(Image.open(path).convert('RGB'),dtype=np.float32)/255.
def filtered(x):
    # Range weights keep window/tower edges; two-pixel radius confines blur.
    padded=np.pad(x,((2,2),(2,2),(0,0)),mode='reflect')
    weighted=np.zeros_like(x); weight=np.zeros((*x.shape[:2],1),np.float32)
    for dy in range(-2,3):
        for dx in range(-2,3):
            shifted=padded[2+dy:2+dy+x.shape[0],2+dx:2+dx+x.shape[1]]
            rgb=np.mean((shifted-x)**2,axis=2,keepdims=True)
            w=np.exp(-rgb/(2*.075**2)-(dx*dx+dy*dy)/(2*1.15**2))
            weighted+=w*shifted;weight+=w
    return .18*x+.82*(weighted/weight)
def stats(path):
    a=read(path)
    l=a@np.array([.2126,.7152,.0722])
    return {'file':path.name,'width':a.shape[1],'height':a.shape[0],'bytes':path.stat().st_size,
            'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'mean_luminance':float(l.mean()),'luminance_variance':float(l.var())}
def timings(p):
    text=(p.parent/'render.log').read_text(errors='replace')
    seconds=re.findall(r'Time: (\d+):(\d+\.\d+) \(Saving:',text)
    return round(int(seconds[-1][0])*60+float(seconds[-1][1]),2)
def roughness(a):
    # Proxy only: median absolute 4-neighbour high-pass residual in matched
    # low-gradient areas of the higher-sample image. Not absolute noise/PSNR.
    l=a@np.array([.2126,.7152,.0722])
    center=l[1:-1,1:-1]
    lap=center-(l[:-2,1:-1]+l[2:,1:-1]+l[1:-1,:-2]+l[1:-1,2:])/4
    return lap
a,b=read(low),read(high)
assert a.shape==b.shape==(960,540,3)
start=time.perf_counter(); c=filtered(b); elapsed=time.perf_counter()-start
im=Image.fromarray(np.clip(c*255+.5,0,255).astype('uint8'))
im.save(dest/'tokyo.png');im.save(dest/'tokyo.webp',quality=85,method=6)
# This mask excludes strong edges in higher-sample reference, not all texture.
ref=roughness(b); mask=np.abs(ref)<.045
report={'environment':'Blender 4.3.2 / CPU 8 threads / 540x960; no OIDN in local build',
        'comparison':[],'metric':'median absolute luminance Laplacian, matched pixels selected by abs(96-sample Laplacian)<0.045; includes real texture, not isolated noise',
        'finish':{'algorithm':'5x5 joint RGB bilateral, 82% blend, range sigma .075, spatial sigma 1.15px','seconds':round(elapsed,3),
                  'webp':stats(dest/'tokyo.webp'),'png':stats(dest/'tokyo.png')}}
for p,n,x in [(low,32,a),(high,96,b)]:
    report['comparison'].append({'samples':n,'render_seconds':timings(p),'denoising':False,'png':stats(p),
         'webp':stats(p.with_suffix('.webp')),'highpass_proxy':float(np.median(np.abs(roughness(x)[mask])))})
report['finish']['highpass_proxy']=float(np.median(np.abs(roughness(c)[mask])))
assert report['finish']['webp']['luminance_variance']>1e-6
(dest/'quality-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report,indent=2))
