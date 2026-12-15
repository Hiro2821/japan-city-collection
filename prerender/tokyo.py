"""Tokyo pre-render prototype. Run: blender -b -t 2 -P prerender/tokyo.py -- /tmp/tokyo.png"""
import bpy, bmesh, math, random, sys, json, time
from pathlib import Path
from mathutils import Vector
started=time.monotonic()
def checkpoint(label):
    print(f'PHASE {label}: {time.monotonic()-started:.2f}s', flush=True)
random.seed(42)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
def mat(name,c,metal=0,rough=.6):
    m=bpy.data.materials.new(name); m.diffuse_color=(*c,1); m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*c,1); p.inputs['Metallic'].default_value=metal; p.inputs['Roughness'].default_value=rough
    return m
con=mat('Concrete',(.42,.44,.46)); glass=mat('Glass',(.13,.24,.32),.55,.22); road=mat('Asphalt',(.065,.07,.075)); green=mat('Foliage',(.09,.23,.07)); red=mat('Tower vermilion',(.65,.075,.025)); white=mat('Tower white',(.8,.8,.76))
cube_meshes={}
def cube(name,loc,dim,m):
    if m.name not in cube_meshes:
        mesh=bpy.data.meshes.new('Shared cube '+m.name)
        mesh.from_pydata([(-.5,-.5,-.5),(.5,-.5,-.5),(.5,.5,-.5),(-.5,.5,-.5),(-.5,-.5,.5),(.5,-.5,.5),(.5,.5,.5),(-.5,.5,.5)],[],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
        mesh.materials.append(m); mesh.update(); cube_meshes[m.name]=mesh
    o=bpy.data.objects.new(name,cube_meshes[m.name]); s.collection.objects.link(o); o.location=loc; o.scale=dim; return o
beam_meshes={}
def beam(a,b,r,m):
    a,b=Vector(a),Vector(b); d=b-a
    if d.length<1e-8: return
    if m.name not in beam_meshes:
        mesh=bpy.data.meshes.new('Shared beam '+m.name)
        verts=[(math.cos(i*math.tau/8),math.sin(i*math.tau/8),z) for z in (-.5,.5) for i in range(8)]
        faces=[tuple(reversed(range(8))),tuple(range(8,16))]+[(i,(i+1)%8,(i+1)%8+8,i+8) for i in range(8)]
        mesh.from_pydata(verts,[],faces); mesh.materials.append(m); mesh.update(); beam_meshes[m.name]=mesh
    o=bpy.data.objects.new('Beam',beam_meshes[m.name]); s.collection.objects.link(o)
    o.location=(a+b)/2; o.scale=(r,r,d.length); o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
paving=mat('Sidewalk',(.32,.33,.34)); marking=mat('Road paint',(.72,.72,.64))
cube('Ground',(0,0,-.3),(240,240,.6),paving)
for i in range(-4,5):
    cube('Street',(i*25,0,.01),(5,240,.08),road); cube('Street',(0,i*25,.02),(240,5,.08),road)
facades=[con,mat('Warm stone',(.48,.39,.30)),mat('Pale concrete',(.65,.64,.60)),mat('Slate',(.22,.25,.28))]
roof=mat('Roof membrane',(.16,.17,.18))
frame=mat('Window mullions',(.19,.20,.21),.35,.42)
window_glass=[glass,mat('Blue grey glazing',(.20,.29,.34),.45,.26),mat('Warm grey glazing',(.30,.29,.25),.35,.30)]
for i in range(-4,5):
    for j in range(-4,4):
        for k in range(3):
            q=j*25+6+k*5
            cube('Lane marking',(i*25,q,.065),(.12,2,.02),marking)
            cube('Lane marking',(q,i*25,.075),(2,.12,.02),marking)
for x in range(-4,4):
    for y in range(-4,4):
        if abs(x+.5)<1 and abs(y+.5)<1: continue
        for dx,dy in [(-5,-5),(5,5)]:
            px=(x+.5)*25+dx; py=(y+.5)*25+dy; h=random.uniform(7,38)
            w=random.uniform(6.4,9.0); d=random.uniform(6.4,9.0)
            facade=random.choice(facades)
            cube('Building',(px,py,h/2),(w,d,h),facade)
            style=(x-y+int(dx))%3
            glazing=window_glass[style]
            for z in range(2,int(h),3):
                if style==0:
                    cube('Ribbon glazing',(px,py,z),(w+.04,d+.04,1.25),glazing)
                else:
                    for side in (-1,1):
                        for k in (-1,0,1):
                            cube('Window',(px+k*w/3,py+side*(d/2+.025),z),(w*.24,.06,1.5),glazing)
                            cube('Window',(px+side*(w/2+.025),py+k*d/3,z),(.06,d*.24,1.5),glazing)
                    if style==2:
                        cube('Floor trim',(px,py,z-1),(w+.12,d+.12,.13),frame)
            cube('Roof cap',(px,py,h+.12),(w+.15,d+.15,.24),roof)
            if h>18:
                cube('Roof service core',(px+w*.16,py,h+.85),(w*.32,d*.35,1.7),facade)
            if h>28:
                cube('Upper setback',(px,py,h+2),(w*.65,d*.65,4),facade)
                cube('Upper glazing',(px,py,h+2),(w*.65+.04,d*.65+.04,1.2),glass)
checkpoint('buildings and roads')
bark=mat('Tree bark',(.12,.075,.035))
leaves=[green,mat('Olive leaves',(.16,.25,.055)),mat('Deep leaves',(.045,.13,.035))]
leaf_meshes={}
def crown(radius,loc,m):
    if m.name not in leaf_meshes:
        mesh=bpy.data.meshes.new('Shared crown '+m.name)
        bm=bmesh.new()
        bmesh.ops.create_icosphere(bm,subdivisions=2,radius=1)
        bm.to_mesh(mesh); bm.free()
        mesh.materials.append(m)
        for poly in mesh.polygons: poly.use_smooth=True
        leaf_meshes[m.name]=mesh
    o=bpy.data.objects.new('Tree crown',leaf_meshes[m.name])
    s.collection.objects.link(o); o.location=loc; o.scale=(radius,radius,radius)
cube('Park lawn',(0,0,.07),(19,19,.14),green)
for i in range(36):
    a=i*math.tau/36; r=random.uniform(13,23); x,y=r*math.cos(a),r*math.sin(a)
    if min(abs(x-round(x/25)*25),abs(y-round(y/25)*25))<3: continue
    h=random.uniform(2.8,4.6)
    beam((x,y,0),(x,y,h),.16,bark)
    for j in range(4):
        crown(random.uniform(.9,1.6),(x+random.uniform(-.8,.8),y+random.uniform(-.8,.8),h+random.uniform(-.4,.8)),random.choice(leaves))
checkpoint('vegetation')
levels=[(0,9),(6,7.5),(12,6),(18,4.8),(25,3.6),(32,2.7),(40,2),(47,1.5),(54,1.1),(59,.75),(64,.45)]
def corners(z,r): return [(r,r,z),(-r,r,z),(-r,-r,z),(r,-r,z)]
for k in range(len(levels)-1):
    lo,hi=corners(*levels[k]),corners(*levels[k+1]); m=red if (levels[k][0]//12)%2==0 else white
    for j in range(4):
        n=(j+1)%4
        for a,b in [(lo[j],hi[j]),(lo[j],lo[n]),(lo[j],hi[n]),(lo[n],hi[j])]: beam(a,b,.12,m)
beam((0,0,64),(0,0,75),.22,red)
cube('Main observation deck',(0,0,34),(6.4,6.4,2.8),white)
cube('Main deck windows',(0,0,34.2),(6.45,6.45,1.5),glass)
cube('Upper observation deck',(0,0,55),(2.8,2.8,1.8),white)
cube('Upper deck windows',(0,0,55),(2.85,2.85,.9),glass)
checkpoint('tower')
bpy.ops.object.light_add(type='SUN',location=(0,0,80)); bpy.context.object.rotation_euler=(.45,-.6,-.5); bpy.context.object.data.energy=2.5
s.world=bpy.data.worlds.new('Sky'); s.world.use_nodes=True
bg=s.world.node_tree.nodes.get('Background'); sky=s.world.node_tree.nodes.new('ShaderNodeTexSky'); sky.sky_type='MULTIPLE_SCATTERING' if bpy.app.version >= (5,0,0) else 'NISHITA'; sky.sun_elevation=math.radians(35); s.world.node_tree.links.new(sky.outputs['Color'],bg.inputs['Color']); bg.inputs['Strength'].default_value=.35
bpy.ops.object.camera_add(location=(110,-145,100)); cam=bpy.context.object; cam.rotation_euler=(Vector((0,0,25))-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.lens=48; s.camera=cam
s.render.engine='CYCLES'; s.cycles.samples=32; s.cycles.use_denoising=bpy.app.version >= (5,0,0)
# Distribution builds may expose no explicit denoiser enum. Preserve the
# previously working default rather than forcing an unavailable backend.
try:
    if s.cycles.use_denoising:
        s.cycles.denoiser='OPENIMAGEDENOISE'
except (TypeError, ValueError, RuntimeError) as exc:
    print('Explicit denoiser unavailable; retaining default:', exc, flush=True)
print('Blender version:', bpy.app.version_string, flush=True)
s.render.resolution_x=540; s.render.resolution_y=960; s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'; s.render.filepath=sys.argv[sys.argv.index('--')+1] if '--' in sys.argv else '/tmp/tokyo.png'
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if len(args)>1 and args[1]=='--sequence':
    folder=Path(args[0]).parent/'frames'; folder.mkdir(parents=True,exist_ok=True)
    count=int(args[2]) if len(args)>2 else 5
    if not 2<=count<=60: raise ValueError('frame count must be 2..60')
    s.render.image_settings.file_format='WEBP'
    s.render.image_settings.quality=85
    names=[]
    for i in range(count):
        t=i/(count-1); a=math.radians(-53+24*t); radius=182-25*t
        cam.location=(radius*math.cos(a),radius*math.sin(a),100-18*t)
        cam.rotation_euler=(Vector((0,0,25))-cam.location).to_track_quat('-Z','Y').to_euler()
        name=f'frame-{i:04d}.webp'; s.render.filepath=str(folder/name)
        bpy.ops.render.render(write_still=True); names.append(name)
    (folder/'manifest.json').write_text(json.dumps({'frames':names}),encoding='utf-8')
else:
    checkpoint('render start')
    bpy.ops.render.render(write_still=True)
    checkpoint('render complete')
