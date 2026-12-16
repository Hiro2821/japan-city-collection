"""Produce deterministic, clearly synthetic images for browser retry tests.
These are not render-quality evidence or actual Tokyo frames.
"""
from pathlib import Path
from PIL import Image, ImageDraw
import sys,json
root=Path(sys.argv[1])
frame_dir=root/'frames'
frame_dir.mkdir(parents=True,exist_ok=True)
names=[]
for i in range(5):
    im=Image.new('RGB',(540,960),(21+25*i,39,68))
    d=ImageDraw.Draw(im)
    d.rectangle((65+60*i,200,165+60*i,700),fill=(235,180,85))
    name=f'frame-{i:04d}.webp'
    names.append(name);im.save(frame_dir/name,quality=85)
    if i==0:im.save(root/'tokyo.png')
(frame_dir/'manifest.json').write_text(json.dumps({'frames':names}))
