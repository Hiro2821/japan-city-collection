"""Finish and validate the 60-frame v18 lighting sequence without re-rendering.
Shards carry deterministic camera/render metadata and checksummed delivery files.
"""
import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np
from image_finish import read, filtered

def load(p):
    return json.loads(p.read_text(encoding='utf-8'))

def write(p, data):
    p.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def name(i,ext='webp'):
    return f'frame-{i:04d}.{ext}'

def metrics(p):
    a=read(p)
    assert a.shape==(960,540,3), (p,a.shape)
    l=a@np.array([.2126,.7152,.0722])
    assert float(l.var())>1e-6, f'blank {p}'
    assert np.isfinite(a).all()
    return {'file':p.name,'width':540,'height':960,'bytes':p.stat().st_size,
            'sha256':digest(p),'mean_luminance':float(l.mean()),
            'luminance_variance':float(l.var()),
            'mean_rgb':[float(x) for x in a.mean(axis=(0,1))]},l

def finish(raw,destination):
    info=load(raw/'render-info.json')
    destination.mkdir(parents=True,exist_ok=True)
    config=info['config']
    assert info['samples']==96 and info['seed']==0 and info['denoising'] is False
    assert abs(info['exposure']-.05)<1e-6 and abs(info['sun_energy']-.11)<1e-6
    entries=[]
    for r in info['frames']:
        i=r['index']; raw_path=raw/name(i,'png')
        assert raw_path.stat().st_size==r['bytes']
        before=time.monotonic()
        a=read(raw_path)
        assert a.shape==(960,540,3)
        c=filtered(a)
        im=Image.fromarray(np.clip(c*255+.5,0,255).astype('uint8'))
        out=destination/name(i)
        im.save(out,quality=config['webp_quality'],method=6)
        poster=None
        if i==0:
            poster=destination/'tokyo.png'
            im.save(poster)
        stats,_=metrics(out)
        entries.append({**r,'raw_sha256':digest(raw_path),'render_bytes':r['bytes'],
                        'finish_and_encode_seconds':round(time.monotonic()-before,3),
                        **stats,'poster_bytes':poster.stat().st_size if poster else None})
    write(destination/'shard-report.json',{**info,'frames':entries})
    print('Finished',len(entries),'frames;',sum(x['bytes'] for x in entries),'WebP bytes')

def assemble(shards,destination,config_file,reference):
    cfg=load(config_file)
    out=destination/'frames'; out.mkdir(parents=True,exist_ok=True)
    entries={}; meta=[]; poster_path=destination/'tokyo.png'
    for report in sorted(shards.glob('*/shard-report.json')):
        data=load(report)
        assert data['config']==cfg
        assert data['samples']==96 and data['seed']==0 and data['denoising'] is False
        assert abs(data['exposure']-.05)<1e-6 and abs(data['sun_energy']-.11)<1e-6
        meta.append({k:v for k,v in data.items() if k not in ('config','frames')})
        for entry in data['frames']:
            i=entry['index']; assert i not in entries and 0<=i<cfg['frames']
            assert abs(entry['t']-i/(cfg['frames']-1))<1e-10
            p=report.parent/name(i); assert p.stat().st_size==entry['bytes'] and digest(p)==entry['sha256']
            shutil.copy2(p,out/name(i));entries[i]=entry
            if i==0:
                poster=report.parent/'tokyo.png'
                assert poster.stat().st_size==entry['poster_bytes']
                shutil.copy2(poster,poster_path)
    assert sorted(entries)==list(range(cfg['frames'])), f'Missing/extra frames {sorted(entries)}'
    assert len({json.dumps(x,sort_keys=True) for x in meta})==1, 'Shard render settings differ'
    assert len({entries[i]['sha256'] for i in entries})==cfg['frames'],'Duplicate image bytes'
    assert poster_path.is_file()
    with Image.open(poster_path) as p: assert p.size==(540,960)
    frames=[];transitions=[];prev=None
    for i in range(cfg['frames']):
        stats,l=metrics(out/name(i)); assert stats['sha256']==entries[i]['sha256']
        frames.append({**entries[i],**stats})
        if prev is not None:
            delta=float(np.mean(np.abs(l-prev)))
            assert delta>1e-5,'Duplicate/effectively static images'
            transitions.append({'to':i,'mean_absolute_luminance_change':delta})
        prev=l
    names=[name(i) for i in range(cfg['frames'])]
    write(out/'manifest.json',{'frames':names})
    sizes=[x['bytes'] for x in frames]
    ref_stats,_=metrics(reference)
    near=frames[22]
    rep=[0,15,22,30,45,59]
    sheet=Image.new('RGB',(3*216,2*416),(17,18,24)); d=ImageDraw.Draw(sheet)
    for k,i in enumerate(rep):
        with Image.open(out/name(i)) as im:
            img=im.convert('RGB').resize((216,384),Image.Resampling.LANCZOS)
            x=(k%3)*216; y=(k//3)*416
            sheet.paste(img,(x,y)); d.text((x+10,y+392),f'Frame {i:02d} / 59',fill=(234,234,234))
    sheet.save(destination/'representatives.jpg',quality=92)
    report={'config':cfg,'environment':meta[0],'frame_count':len(frames),'frames':frames,
            'transitions':transitions,'total_webp_bytes':sum(sizes),'mean_webp_bytes':sum(sizes)/len(sizes),
            'min_webp_bytes':min(sizes),'max_webp_bytes':max(sizes),
            'initial_3_webp_bytes':sum(sizes[:3]),'first_webp_bytes':sizes[0],
            'manifest_bytes':(out/'manifest.json').stat().st_size,
            'emergency_png_bytes':poster_path.stat().st_size,'total_delivery_image_bytes':sum(sizes)+poster_path.stat().st_size,
            'render_seconds_sum_across_parallel_shards':sum(x['seconds'] for x in frames),
            'max_adjacent_luminance_change':max(x['mean_absolute_luminance_change'] for x in transitions),
            'reference_v18_nearby_camera_comparison':{'reference_t':.38,'sequence_frame_index':22,'sequence_t':near['t'],
                'reference_mean_luminance':ref_stats['mean_luminance'],'sequence_mean_luminance':near['mean_luminance'],
                'reference_mean_rgb':ref_stats['mean_rgb'],'sequence_mean_rgb':near['mean_rgb'],
                'warning':'Different camera position and possibly Blender build; not an exact pixel comparison.'},
            'representative_frames':rep,'integrity_passed':True,'target_webp_bytes':7_500_000,
            'delivery_budget_met':sum(sizes)<=7_500_000,
            'visual_approval':'pending human/agent visual inspection; this report tests integrity, not realism'}
    write(destination/'quality-report.json',report)
    print('Assembled',len(frames),'unique WebP images;',sum(sizes),'bytes; initial 3:',sum(sizes[:3]))
    assert report['delivery_budget_met'],'Delivery budget exceeded; inspect quality-report before release'

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='command',required=True)
    f=sub.add_parser('finish'); f.add_argument('raw',type=Path); f.add_argument('destination',type=Path)
    a=sub.add_parser('assemble'); a.add_argument('shards',type=Path);a.add_argument('destination',type=Path)
    a.add_argument('--config',type=Path,required=True);a.add_argument('--reference',type=Path,required=True)
    args=parser.parse_args()
    if args.command=='finish':finish(args.raw,args.destination)
    else:assemble(args.shards,args.destination,args.config,args.reference)
