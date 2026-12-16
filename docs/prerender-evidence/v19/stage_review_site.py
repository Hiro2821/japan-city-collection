"""Stage a verified v19 artifact into the existing independent owner-only Site.

Run after downloading/validating the finished tokyo-blue-hour-60 ZIP and
visually inspecting representatives.jpg, from a current Site source checkout.
This script changes no hosting settings; publish with the Sites workflow.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

PROJECT='appgprj_6b22221a816c8191bac643a507ef91c2'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def stage(artifact,site):
    hosting=read(site/'.openai/hosting.json')
    assert hosting['project_id']==PROJECT and hosting['static']['directory']=='dist'
    q=read(artifact/'quality-report.json');browser=read(artifact/'browser-report.json')
    initial=read(artifact/'initial-load-report.json');manifest=read(artifact/'frames/manifest.json')
    assert q['frame_count']==60 and q['integrity_passed'] is True and q['delivery_budget_met'] is True
    assert browser['passed'] is True and initial['passed'] is True
    names=[f'frame-{i:04d}.webp' for i in range(60)]
    assert manifest['frames']==names
    assert [e['file'] for e in q['frames']]==names
    for entry in q['frames']:
        f=artifact/'frames'/entry['file']
        assert f.stat().st_size==entry['bytes'] and digest(f)==entry['sha256']
    assert sum(x['bytes'] for x in q['frames'])==q['total_webp_bytes']
    assert (artifact/'tokyo.png').stat().st_size==q['emergency_png_bytes']
    assert initial['initial_webp_file_bytes']==q['initial_3_webp_bytes']
    dist=site/'dist';index=dist/'index.html';old=index.read_text(encoding='utf-8')
    old_status='下のリンクはv17の昼景連番を使用しています。夜景の連番ではありません。Safariで上下にスクロールし、逆再生・表示の保持・読み込みを確認してください。'
    new_status='承認済みのブルーアワー60枚連番を確認できます。静止画と旧昼景の試作は比較用に残しています。Safariで上下にスクロールし、逆再生・表示の保持・読み込みを確認してください。'
    old_nav='<nav><a href="aerial/">空撮・5枚</a><a href="street/">地上・3枚</a></nav>'
    new_nav='<nav><a href="blue-hour/" style="grid-column:1/-1;background:#282e40;border-color:#777e91">夜景・60枚</a><a href="aerial/">旧昼景・空撮5枚</a><a href="street/">旧昼景・地上3枚</a></nav>'
    has_link='href="blue-hour/"' in old
    if not has_link:
        assert old.count(old_status)==1 and old.count(old_nav)==1, 'Site homepage changed; preserve new edits and update deliberately'
        new=old.replace(old_status,new_status).replace(old_nav,new_nav)
        new=new.replace('v18 · ブルーアワー静止画案','v18 · 承認済みブルーアワー静止画').replace('新ライティングの方向性を確認するための試作。','60枚連番の色調の基準。')
    else:new=old
    target=dist/'blue-hour'
    if target.exists():
        # Never overwrite a separately edited candidate.
        for name in names:
            assert digest(target/'frames'/name)==digest(artifact/'frames'/name),'Existing blue-hour content differs'
        assert digest(target/'index.html')==digest(artifact/'index.html')
        assert digest(target/'tokyo.png')==digest(artifact/'tokyo.png')
        assert digest(target/'frames/manifest.json')==digest(artifact/'frames/manifest.json')
    else:
        with tempfile.TemporaryDirectory(dir=dist) as tmp:
            temp=Path(tmp)/'blue-hour'
            temp.mkdir();shutil.copy2(artifact/'index.html',temp/'index.html')
            shutil.copy2(artifact/'tokyo.png',temp/'tokyo.png')
            shutil.copytree(artifact/'frames',temp/'frames')
            temp.rename(target)
    index.write_text(new,encoding='utf-8')
    print(f'Site staged; 60 night frames {q["total_webp_bytes"]} WebP bytes, preserved old comparison pages.')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('artifact',type=Path);p.add_argument('site',type=Path);args=p.parse_args()
    stage(args.artifact,args.site)
