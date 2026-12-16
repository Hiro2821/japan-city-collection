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
con=mat('Concrete',(.28,.30,.31)); glass=mat('Glass',(.065,.13,.19),.45,.24); road=mat('Asphalt',(.045,.05,.056)); green=mat('Foliage',(.055,.15,.035)); red=mat('Tower vermilion',(.57,.038,.012),.13,.42); white=mat('Tower white',(.66,.68,.65))
def tone_variation(material, lo, hi):
    # Object-level variation keeps materials inexpensive while avoiding identical
    # glazing and concrete colors across thousands of authored instances.
    nodes=material.node_tree.nodes; links=material.node_tree.links
    shader=nodes.get('Principled BSDF')
    rgb=tuple(shader.inputs['Base Color'].default_value[:3])
    info=nodes.new('ShaderNodeObjectInfo')
    ramp=nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color=(*(v*lo for v in rgb),1)
    ramp.color_ramp.elements[1].color=(*(min(1,v*hi) for v in rgb),1)
    links.new(info.outputs['Random'],ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'],shader.inputs['Base Color'])
def surface_variation(material, scale, strength, distance):
    nodes=material.node_tree.nodes; links=material.node_tree.links
    noise=nodes.new('ShaderNodeTexNoise'); noise.inputs['Scale'].default_value=scale
    noise.inputs['Detail'].default_value=3
    tex=nodes.new('ShaderNodeNewGeometry'); links.new(tex.outputs['Position'],noise.inputs['Vector'])
    bump=nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value=strength
    bump.inputs['Distance'].default_value=distance
    links.new(noise.outputs['Fac'],bump.inputs['Height'])
    links.new(bump.outputs['Normal'],nodes.get('Principled BSDF').inputs['Normal'])
surface_variation(road,24,.28,.008)
surface_variation(con,7,.19,.014)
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
# A continuous ground plane and low-detail outer districts replace the visible
# edge of the small prototype. These remain authored geometry, not photos.
outer_ground=mat('Distant urban ground',(.24,.27,.29))
cube('Outer ground',(0,0,-.65),(1100,1100,1.1),outer_ground)
cube('Inner ground',(0,0,-.3),(240,240,.6),paving)
for i in range(-4,5):
    cube('Street',(i*25,0,.01),(5,240,.08),road); cube('Street',(0,i*25,.02),(240,5,.08),road)
facades=[con,mat('Warm stone',(.40,.32,.24)),mat('Pale concrete',(.53,.51,.46)),mat('Slate',(.18,.21,.24))]
roof=mat('Roof membrane',(.16,.17,.18))
frame=mat('Window mullions',(.19,.20,.21),.35,.42)
window_glass=[glass,mat('Blue grey glazing',(.12,.20,.26),.45,.26),mat('Warm grey glazing',(.23,.22,.19),.35,.30)]
# Distinct material palettes for weathered stone, dark glazing and rooftop
# services; per-object tint variation is deterministic for a fixed scene.
for m in facades+[roof]: tone_variation(m,.80,1.13)
for m in window_glass: tone_variation(m,.66,1.22)
service=mat('Roof HVAC casing',(.34,.37,.39),.3,.54)
roof_dark=mat('Roof mechanical grille',(.07,.08,.085),.45,.46)
street_rng=random.Random(64)
for i in range(-4,5):
    for j in range(-4,4):
        for k in range(3):
            q=j*25+6+k*5
            cube('Lane marking',(i*25,q,.0515),(.12,2,.003),marking)
            cube('Lane marking',(q,i*25,.0615),(2,.12,.003),marking)
# Visible crosswalks, painted stop bars, curbs and sidewalk strips. Keep the
# central park road reservation clear of painted markings beneath the tower.
for i in range(-3,4):
    for j in range(-3,4):
        if abs(i)<=1 and abs(j)<=1: continue
        x,y=i*25,j*25
        for side in (-1,1):
            for lane in range(-2,3):
                cube('Crosswalk',(x+side*3.5,y+lane*.72,.0615),(.75,.31,.003),marking)
                cube('Crosswalk',(x+lane*.72,y+side*3.5,.0515),(.31,.75,.003),marking)
curb=mat('Poured curb concrete',(.41,.42,.42))
sidewalk=mat('Paved sidewalk',(.31,.32,.33))
surface_variation(sidewalk,12,.22,.008)
for i in range(-4,5):
    for j in range(-4,4):
        q=(j+.5)*25
        for side in (-1,1):
            cube('Raised curb',(i*25+side*2.73,q,.075),(.22,19.2,.15),curb)
            cube('Raised curb',(q,i*25+side*2.73,.075),(19.2,.22,.15),curb)
            cube('Sidewalk',(i*25+side*3.18,q,.06),(.72,19.2,.12),sidewalk)
            cube('Sidewalk',(q,i*25+side*3.18,.06),(19.2,.72,.12),sidewalk)
            if i==0 and j<0:
                cube('Boulevard edge marking',(side*2.35,q,.0515),(.055,17,.003),marking)
# Street furniture and open ground-floor glass on both sides of the approach.
shop_glass=mat('Street-level glazing',(.07,.10,.115),.36,.18)
awning=mat('Unbranded canopy metal',(.12,.16,.17),.35,.42)
column=mat('Arcade concrete',(.42,.41,.38))
def street_frontage(px,py,w,d,h):
    if not (abs(px)<11 and -110<py<-12): return
    face=px-math.copysign(w/2+.04,px)
    face_sign=-math.copysign(1,px)
    cube('Ground-floor glazing',(face,py,.77),(.08,d*.86,1.28),shop_glass)
    for j in range(-3,4):
        cube('Street mullion',(face+face_sign*.04,py+j*d*.12,.77),(.08,.04,1.35),frame)
    for side in (-1,1):
        cube('Arcade pillar',(face+face_sign*.04,py+side*d*.44,.72),(.22,.22,1.44),column)
    cube('Unbranded entrance canopy',(face+face_sign*.25,py,1.55),(.64,d*.82,.12),awning)
    cube('Entrance lintel',(face+face_sign*.05,py,1.43),(.15,d*.84,.14),facade_metal)
facade_metal=mat('Dark facade metal',(.15,.17,.18),.32,.42)
detail_rng=random.Random(871)
def roof_details(x,y,w,d,h,facade):
    if h<9: return
    # Low parapets, mechanical plant and equipment grilles add rooftop scale.
    for side in (-1,1):
        cube('Parapet',(x,y+side*(d/2-.15),h+.39),(w,.18,.52),facade)
        cube('Parapet',(x+side*(w/2-.15),y,h+.39),(.18,d,.52),facade)
    for off in (-.24,.24):
        px=x+w*off; py=y-d*.23
        cube('Mechanical plant',(px,py,h+.56),(w*.20,d*.22,.75),service)
        cube('Vent grille',(px,py,h+.95),(w*.16,d*.18,.06),roof_dark)
for x in range(-4,4):
    for y in range(-4,4):
        if abs(x+.5)<1 and abs(y+.5)<1: continue
        for dx,dy in [(-5,-5),(5,5)]:
            px=(x+.5)*25+dx; py=(y+.5)*25+dy; h=random.uniform(5.5,27); h+=random.uniform(10,18) if random.random()<.13 else 0
            w=random.uniform(6.4,9.0); d=random.uniform(6.4,9.0)
            facade=random.choice(facades)
            cube('Building',(px,py,h/2),(w,d,h),facade)
            street_frontage(px,py,w,d,h)
            style=(x-y+int(dx))%3
            glazing=window_glass[style]
            for z in [1.6+2.1*k for k in range(max(0,int((h-2.3)/2.1)+1))]:
                if style==0:
                    cube('Ribbon glazing',(px,py,z),(w+.026,d+.026,.95),glazing)
                    if abs(px)<13 and py< -12:
                        for side in (-1,1):
                            for k in (-2,-1,0,1,2):
                                cube('Ribbon mullion',(px+k*w/6,py+side*(d/2+.020),z),(.042,.028,.95),frame)
                                cube('Ribbon mullion',(px+side*(w/2+.020),py+k*d/6,z),(.028,.042,.95),frame)
                else:
                    for side in (-1,1):
                        for k in (-1,0,1):
                            cube('Window',(px+k*w/3,py+side*(d/2+.006),z),(w*.24,.018,1.05),glazing)
                            cube('Window',(px+side*(w/2+.006),py+k*d/3,z),(.018,d*.24,1.05),glazing)
                    if style==2:
                        cube('Floor trim',(px,py,z-1),(w+.12,d+.12,.13),frame)
            cube('Roof cap',(px,py,h+.12),(w+.15,d+.15,.24),roof)
            if h>18:
                cube('Roof service core',(px+w*.16,py,h+.85),(w*.32,d*.35,1.7),facade)
            if detail_rng.random()<.74: roof_details(px,py,w,d,h,facade)
            if h>28:
                cube('Upper setback',(px,py,h+2),(w*.65,d*.65,4),facade)
                cube('Upper glazing',(px,py,h+2),(w*.65+.04,d*.65+.04,1.2),glass)
        # Smaller residential and mixed-use infill occupy the empty parcels;
        # their lower massing leaves breathing room around the landmark.
        for dx,dy in [(-5,5),(5,-5)]:
            if detail_rng.random()<.22: continue
            px=(x+.5)*25+dx+detail_rng.uniform(-.7,.7)
            py=(y+.5)*25+dy+detail_rng.uniform(-.7,.7)
            w=detail_rng.uniform(5.1,7.5); d=detail_rng.uniform(5.0,7.6)
            h=detail_rng.uniform(4.5,13.5)
            facade=detail_rng.choice(facades)
            cube('Infill building',(px,py,h/2),(w,d,h),facade)
            street_frontage(px,py,w,d,h)
            for z in [1.4+1.65*k for k in range(max(0,int((h-2)/1.65)+1))]:
                for side in (-1,1):
                    for k in (-1,0,1):
                        cube('Infill window',(px+k*w/3,py+side*(d/2+.006),z),(w*.22,.018,.82),glass)
                        cube('Infill window',(px+side*(w/2+.006),py+k*d/3,z),(.018,d*.22,.82),glass)
            cube('Infill roof',(px,py,h+.12),(w+.1,d+.1,.2),roof)
            if detail_rng.random()<.65: roof_details(px,py,w,d,h,facade)
# Mid/distant skyline, varied block sizes, staggered heights and roof forms.
# Separate RNG preserves the near district's deterministic layout.
far_rng=random.Random(193)
far_walls=[mat('Distance limestone',(.35,.37,.38)),mat('Distance blue grey',(.25,.30,.34)),mat('Distance warm grey',(.38,.35,.32))]
far_glass=mat('Distance glazing',(.19,.25,.29),.18,.4)
far_roof=mat('Distance roofs',(.24,.26,.28))
for m in far_walls+[far_roof,far_glass]: tone_variation(m,.76,1.18)
# Continue the road grid beyond the near district rather than leave an empty
# unbroken gray plane. Stop short of the foreground to avoid z-fighting.
for i in range(-13,14):
    q=i*34
    if abs(i)>4:
        cube('Outer boulevard',(q,0,-.035),(5.5,920,.08),road)
        cube('Outer boulevard',(0,q,-.033),(920,5.5,.08),road)
    else:
        for side in (-1,1):
            cube('Outer boulevard tail',(q,side*295,-.035),(5.5,350,.08),road)
            cube('Outer boulevard tail',(side*295,q,-.033),(350,5.5,.08),road)
for ix in range(-13,14):
    for iy in range(-13,14):
        if max(abs(ix),abs(iy))<=4: continue
        x,y=ix*34,iy*34
        # Offset a few blocks and retain pockets of open space.
        if far_rng.random()<.12: continue
        for ox,oy in [(-7,-7),(7,7)]:
            px=x+ox+far_rng.uniform(-3,3); py=y+oy+far_rng.uniform(-3,3)
            w=far_rng.uniform(9,15); d=far_rng.uniform(9,15)
            h=far_rng.uniform(6,21)
            if far_rng.random()<.10: h+=far_rng.uniform(13,25)
            wall=far_rng.choice(far_walls)
            cube('Outer district building',(px,py,h/2),(w,d,h),wall)
            cube('Outer district roof',(px,py,h+.15),(w+.15,d+.15,.3),far_roof)
            if h>27:
                cube('Outer district setback',(px,py,h+1.6),(w*.68,d*.72,3.2),wall)
                cube('Outer district setback roof',(px,py,h+3.25),(w*.69,d*.73,.18),far_roof)
            if max(abs(ix),abs(iy))<=8:
                for k in range(1,int(h/3)):
                    cube('Outer glazing',(px,py,k*3),(w+.025,d+.025,.75),far_glass)
                if h>24:
                    cube('Outer rooftop core',(px,py,h+1),(w*.48,d*.48,2),wall)
# Shared low-poly sedan meshes, wheels and glazed roof. All unbranded.
traffic_rng=random.Random(130)
car_paints=[mat('Ivory car paint',(.64,.65,.62),.15,.32),
            mat('Graphite car paint',(.07,.08,.09),.2,.28),
            mat('Muted red car paint',(.35,.035,.025),.2,.32)]
rubber=mat('Tyre rubber',(.018,.019,.02),0,.72)
hub=mat('Wheel alloy',(.35,.37,.40),.65,.33)
headlamp=mat('Clear lamp',(.75,.78,.80),.18,.18)
taillamp=mat('Red lamp',(.46,.025,.018),.14,.24)
car_meshes={}
def rounded_box(name,loc,dim,m,offset=.10):
    key=(name,m.name)
    if key not in car_meshes:
        bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1)
        bmesh.ops.bevel(bm,geom=list(bm.edges),offset=offset,segments=2,affect='EDGES')
        mesh=bpy.data.meshes.new('Shared '+name+' '+m.name);bm.to_mesh(mesh);bm.free()
        mesh.materials.append(m);mesh.update();car_meshes[key]=mesh
    o=bpy.data.objects.new(name,car_meshes[key]);s.collection.objects.link(o);o.location=loc;o.scale=dim
    return o
def sedan(px,py,vertical,paint):
    # Dimensions are in the same authored scale as the streets.
    def local(x,y,z): return (px+x,py+y,z) if vertical else (px+y,py+x,z)
    def box(name,x,y,z,w,d,h,m,rounded=False):
        dims=(w,d,h) if vertical else (d,w,h)
        return (rounded_box if rounded else cube)(name,local(x,y,z),dims,m)
    box('Sedan lower body',0,0,.225,.50,1.13,.24,paint,True)
    box('Sedan glazed cabin',0,-.05,.402,.39,.60,.20,glass,True)
    box('Sedan roof',0,-.04,.505,.35,.42,.045,paint,True)
    for y in (-.37,.37):
        for side in (-1,1):
            a=local(side*.235,y,.14); b=local(side*.283,y,.14)
            beam(a,b,.116,rubber)
            beam(local(side*.285,y,.14),local(side*.29,y,.14),.064,hub)
    for side in (-1,1):
        box('Headlamp',side*.17,.559,.244,.115,.026,.075,headlamp)
        box('Tail lamp',side*.17,-.559,.244,.115,.026,.075,taillamp)
for k in range(45):
    street=traffic_rng.choice([-100,-75,-50,-25,25,50,75,100])
    along=traffic_rng.uniform(-95,95)
    if abs(along-round(along/25)*25)<4: continue
    lane=traffic_rng.choice((-1.15,1.15))
    vertical=bool(k%2)
    px,py=(street+lane,along) if vertical else (along,street+lane)
    sedan(px,py,vertical,traffic_rng.choice(car_paints))
# Purposefully placed traffic on the approach, clear of the camera path.
for px,py,paint in [(-1.40,-57,car_paints[0]),(1.38,-46,car_paints[1]),(-1.33,-34,car_paints[2]),(1.35,-18,car_paints[0])]:
    sedan(px,py,True,paint)
# Street lights use shared geometry; no added real-time light emitters or signs.
pole=mat('Street furniture steel',(.20,.22,.23),.45,.44)
fixture=mat('Lamp housing',(.50,.52,.51),.38,.35)
for y in (-112,-92,-68,-43,-18):
    for side in (-1,1):
        x=side*3.2
        beam((x,y,.1),(x,y,2.65),.058,pole)
        beam((x,y,2.65),(x-side*.72,y,2.80),.045,pole)
        cube('Lamp head',(x-side*.78,y,2.80),(.30,.15,.09),fixture)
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
        # Shared, irregular tree crowns preserve render efficiency. Leaf color
        # and silhouette are procedural, not external image assets.
        for v in mesh.vertices:
            q=v.co; scale=1+.10*math.sin(q.x*13+q.y*9+q.z*17)+.08*math.cos(q.y*18-q.z*11)
            v.co*=scale
        mesh.update()
        for poly in mesh.polygons: poly.use_smooth=True
        leaf_meshes[m.name]=mesh
    o=bpy.data.objects.new('Tree crown',leaf_meshes[m.name])
    s.collection.objects.link(o); o.location=loc; o.scale=(radius,radius*.85,radius*1.05)
cube('Park lawn',(0,0,.095),(23,23,.18),green)
plaza=mat('Plaza stone',(.39,.38,.34))
cube('Tower plaza',(0,0,.22),(10,10,.13),plaza)
for a in (0,math.pi/2):
    path=cube('Park footpath',(0,0,.215),(2,23,.12),plaza)
    path.rotation_euler.z=a
for x in (-9,9):
    for y in (-9,9):
        cube('Tower foundation',(x,y,.4),(2.3,2.3,.8),con)
for i in range(36):
    a=i*math.tau/36; r=random.uniform(13,23); x,y=r*math.cos(a),r*math.sin(a)
    if min(abs(x-round(x/25)*25),abs(y-round(y/25)*25))<3: continue
    h=random.uniform(2.8,4.6)
    beam((x,y,0),(x,y,h),.16,bark)
    for j in range(4):
        crown(random.uniform(.9,1.6),(x+random.uniform(-.8,.8),y+random.uniform(-.8,.8),h+random.uniform(-.4,.8)),random.choice(leaves))
street_trees=random.Random(91)
for x in range(-3,4):
    for y in range(-3,4):
        if abs(x)<=1 and abs(y)<=1: continue
        for side in (-1,1):
            px=x*25+side*3.5; py=y*25+street_trees.uniform(7,17)
            h=street_trees.uniform(1.8,2.6)
            beam((px,py,.05),(px,py,h),.10,bark)
            for j in range(3):
                crown(street_trees.uniform(.58,.90),(px+street_trees.uniform(-.3,.3),py+street_trees.uniform(-.35,.35),h+street_trees.uniform(-.2,.5)),street_trees.choice(leaves))
checkpoint('vegetation')
levels=[(0,9),(6,7.5),(12,6),(18,4.8),(25,3.6),(32,2.7),(40,2),(47,1.5),(54,1.1),(59,.75),(64,.45)]
def corners(z,r): return [(r,r,z),(-r,r,z),(-r,-r,z),(r,-r,z)]
for k in range(len(levels)-1):
    lo,hi=corners(*levels[k]),corners(*levels[k+1]); m=red if k in (0,1,4,5,8,9) else white
    for j in range(4):
        n=(j+1)%4
        beam(lo[j],hi[j],.21,m)
        for a,b in [(lo[j],lo[n]),(lo[j],hi[n]),(lo[n],hi[j])]: beam(a,b,.135,m)
        mid=tuple((u+v)/2 for u,v in zip(lo[j],hi[j]))
        mid_next=tuple((u+v)/2 for u,v in zip(lo[n],hi[n]))
        beam(mid,mid_next,.085,m)
beam((0,0,64),(0,0,75),.22,red)
cube('Main observation deck',(0,0,34),(6.4,6.4,2.8),white)
cube('Main deck windows',(0,0,34.2),(6.45,6.45,1.5),glass)
for z in (33.3,35.15):
    cube('Deck rim',(0,0,z),(6.7,6.7,.28),white)
for side in (-1,1):
    for k in range(-4,5):
        cube('Deck mullion',(k*.68,side*3.24,34.2),(.075,.06,1.55),white)
        cube('Deck mullion',(side*3.24,k*.68,34.2),(.06,.075,1.55),white)
cube('Upper observation deck',(0,0,55),(2.8,2.8,1.8),white)
cube('Upper deck windows',(0,0,55),(2.85,2.85,.9),glass)
checkpoint('tower')
bpy.ops.object.light_add(type='SUN',location=(0,0,80))
sun=bpy.context.object
sun.rotation_euler=Vector((-.62,.44,-.60)).to_track_quat('-Z','Y').to_euler()
sun.data.energy=3.15; sun.data.angle=math.radians(1.1)
s.view_settings.view_transform='AgX'; s.view_settings.exposure=-.18; s.view_settings.look='AgX - Medium High Contrast'
s.world=bpy.data.worlds.new('Sky'); s.world.use_nodes=True
bg=s.world.node_tree.nodes.get('Background'); sky=s.world.node_tree.nodes.new('ShaderNodeTexSky'); sky.sky_type='MULTIPLE_SCATTERING' if bpy.app.version >= (5,0,0) else 'NISHITA'; sky.sun_elevation=math.radians(38); sky.sun_rotation=math.radians(325); sky.sun_disc=False; s.world.node_tree.links.new(sky.outputs['Color'],bg.inputs['Color']); bg.inputs['Strength'].default_value=.30
# Separate the camera backdrop from physical sky illumination. Add depth-based
# aerial perspective in the compositor (no costly volumetric ray marching).
wn=s.world.node_tree.nodes; wl=s.world.node_tree.links
output=wn.get('World Output'); camera_bg=wn.new('ShaderNodeBackground')
# Camera-only procedural blue sky, with a pale horizon and gently
# varying cloud cover. The physical Nishita world still lights the geometry.
direction=wn.new('ShaderNodeTexCoord')
axis=wn.new('ShaderNodeSeparateXYZ'); wl.new(direction.outputs['Normal'],axis.inputs[0])
abs_z=wn.new('ShaderNodeMath'); abs_z.operation='ABSOLUTE'; wl.new(axis.outputs['Z'],abs_z.inputs[0])
gradient=wn.new('ShaderNodeValToRGB')
gradient.color_ramp.elements[0].position=0
gradient.color_ramp.elements[0].color=(.64,.75,.84,1)
gradient.color_ramp.elements[1].position=.85
gradient.color_ramp.elements[1].color=(.12,.31,.59,1)
wl.new(abs_z.outputs[0],gradient.inputs['Fac'])
clouds=wn.new('ShaderNodeTexNoise'); clouds.inputs['Scale'].default_value=4.5
clouds.inputs['Detail'].default_value=2.3; clouds.inputs['Roughness'].default_value=.60
wl.new(direction.outputs['Normal'],clouds.inputs['Vector'])
cloud_ramp=wn.new('ShaderNodeValToRGB')
cloud_ramp.color_ramp.elements[0].position=.54; cloud_ramp.color_ramp.elements[0].color=(0,0,0,1)
cloud_ramp.color_ramp.elements[1].position=.75; cloud_ramp.color_ramp.elements[1].color=(.44,.44,.44,1)
wl.new(clouds.outputs['Fac'],cloud_ramp.inputs['Fac'])
cloud_mix=wn.new('ShaderNodeMixRGB'); cloud_mix.inputs[2].default_value=(.80,.84,.87,1)
wl.new(cloud_ramp.outputs['Color'],cloud_mix.inputs[0]); wl.new(gradient.outputs['Color'],cloud_mix.inputs[1])
wl.new(cloud_mix.outputs[0],camera_bg.inputs['Color'])
camera_bg.inputs['Strength'].default_value=.85
light_path=wn.new('ShaderNodeLightPath'); mix=wn.new('ShaderNodeMixShader')
wl.new(light_path.outputs['Is Camera Ray'],mix.inputs[0])
wl.new(bg.outputs[0],mix.inputs[1]); wl.new(camera_bg.outputs[0],mix.inputs[2])
wl.new(mix.outputs[0],output.inputs['Surface'])
s.world.mist_settings.start=180
s.world.mist_settings.depth=380
s.world.mist_settings.falloff='LINEAR'
s.view_layers[0].use_pass_mist=True
s.use_nodes=True
cn=s.node_tree.nodes; cl=s.node_tree.links; cn.clear()
render_layers=cn.new('CompositorNodeRLayers'); composite=cn.new('CompositorNodeComposite')
factor=cn.new('CompositorNodeMath'); factor.operation='MULTIPLY'; factor.inputs[1].default_value=.42
haze=cn.new('CompositorNodeMixRGB'); haze.blend_type='MIX'; haze.inputs[2].default_value=(.42,.54,.67,1)
cl.new(render_layers.outputs['Mist'],factor.inputs[0]); cl.new(factor.outputs[0],haze.inputs[0])
cl.new(render_layers.outputs['Image'],haze.inputs[1]); cl.new(haze.outputs[0],composite.inputs['Image'])
bpy.ops.object.camera_add(location=(110,-145,100)); cam=bpy.context.object; cam.rotation_euler=(Vector((0,0,25))-cam.location).to_track_quat('-Z','Y').to_euler(); cam.data.lens=48; s.camera=cam
s.render.engine='CYCLES'; s.cycles.samples=48; s.cycles.use_denoising=bpy.app.version >= (5,0,0)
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
def blue_hour():
    """Opt-in cinematic lighting study; retains v17 daytime defaults."""
    rng=random.Random(1818)
    sun.data.energy=.11
    sun.data.color=(.48,.60,1)
    sun.rotation_euler=Vector((-.78,.32,-.22)).to_track_quat('-Z','Y').to_euler()
    for link in list(bg.inputs['Color'].links): wl.remove(link)
    bg.inputs['Color'].default_value=(.065,.105,.22,1)
    bg.inputs['Strength'].default_value=.48
    gradient.color_ramp.elements[0].color=(.24,.15,.13,1)
    gradient.color_ramp.elements.new(.20).color=(.045,.083,.18,1)
    gradient.color_ramp.elements[-1].color=(.008,.018,.055,1)
    cloud_mix.inputs[2].default_value=(.075,.085,.14,1)
    camera_bg.inputs['Strength'].default_value=.68
    haze.inputs[2].default_value=(.025,.039,.075,1)
    factor.inputs[1].default_value=.32
    s.view_settings.exposure=.05
    def emitter(name,color,strength):
        m=mat(name,color,0,.32)
        shader=m.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Emission Color'].default_value=(*color,1)
        shader.inputs['Emission Strength'].default_value=strength
        return m
    lit=[emitter('Warm occupied window',(.95,.54,.25),1.6),
         emitter('Neutral occupied window',(.72,.82,.95),1.05),
         emitter('Dim occupied window',(.85,.68,.43),.55)]
    # Use per-instance data overrides rather than modifying shared mesh materials.
    # A random subset of windows is lit; bands are broken into individual panes.
    for obj in list(s.objects):
        if obj.name.startswith(('Window','Infill window')) and rng.random()<.36:
            obj.material_slots[0].link='OBJECT'; obj.material_slots[0].material=rng.choice(lit)
        elif obj.name.startswith(('Ribbon glazing','Outer glazing')):
            x,y,z=obj.location; w,d,height=obj.scale
            for side in (-1,1):
                for k in range(-2,3):
                    if rng.random()<.38:
                        cube('Occupied ribbon pane',(x+k*w/5,y+side*(d/2+.012),z),(w*.155,.016,height*.83),rng.choice(lit))
                    if rng.random()<.38:
                        cube('Occupied ribbon pane',(x+side*(w/2+.012),y+k*d/5,z),(.016,d*.155,height*.83),rng.choice(lit))
    # Tower floodlights provide a warm focal point without making the whole
    # tower surface emissive. Small lights reinforce the deck and antenna.
    def area(name,position,target,energy,color,size):
        data=bpy.data.lights.new(name,'AREA'); data.energy=energy; data.color=color; data.shape='DISK'; data.size=size
        ob=bpy.data.objects.new(name,data); s.collection.objects.link(ob); ob.location=position
        ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    for j in range(4):
        a=j*math.tau/4+math.pi/4
        for z,r,aim,power in [(5,18,17,2200),(23,12,35,1500),(45,7,58,600)]:
            area('Tower warm wash',(r*math.cos(a),r*math.sin(a),z),(0,0,aim),power,(1,.42,.115),5)
    deck=emitter('Tower deck warm interior',(1,.62,.26),2.2)
    for obj in s.objects:
        if obj.name.startswith(('Main deck windows','Upper deck windows')):
            obj.material_slots[0].link='OBJECT'; obj.material_slots[0].material=deck
    beacon=emitter('Tower aviation light',(1,.055,.026),5)
    for z in (48,60,74.8):
        cube('Tower beacon',(0,0,z),(.40,.40,.35),beacon)
    for material,color,strength in [(headlamp,(.72,.85,1),4),(taillamp,(1,.025,.012),3),(fixture,(1,.72,.32),2.8)]:
        shader=material.node_tree.nodes.get('Principled BSDF'); shader.inputs['Emission Color'].default_value=(*color,1); shader.inputs['Emission Strength'].default_value=strength
    for y in (-112,-92,-68,-43,-18):
        for side in (-1,1):
            area('Boulevard lamp',(side*2.4,y,2.65),(side*1.5,y,0),12,(1,.68,.30),.8)
    road.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.38
    # Restrained lens bloom in linear light; no simulated rain or logos.
    glare=cn.new('CompositorNodeGlare'); glare.glare_type='FOG_GLOW'; glare.quality='HIGH'; glare.threshold=1.3; glare.size=7
    cl.new(haze.outputs[0],glare.inputs['Image']); cl.new(glare.outputs['Image'],composite.inputs['Image'])

def place_camera(t,street=False,lighting=True):
    if street:
        cam.location=(-.32+.64*t,-66+24*t,.67)
        target=Vector((0,0,23+8*t))
        cam.data.lens=22
        if lighting:
            sun.rotation_euler=Vector((-.12,.54,-.84)).to_track_quat('-Z','Y').to_euler()
            sun.data.energy=3.4; s.view_settings.exposure=.12
    else:
        a=math.radians(-53+24*t); radius=182-25*t
        cam.location=(radius*math.cos(a),radius*math.sin(a),100-18*t)
        target=Vector((0,0,25)); cam.data.lens=48
        if lighting:
            sun.rotation_euler=Vector((-.62,.44,-.60)).to_track_quat('-Z','Y').to_euler()
            sun.data.energy=3.15; s.view_settings.exposure=-.18
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler()
def validate_street_camera(output):
    # Sample the path, check clearance near the camera and central tower
    # sightlines. This is a geometry test, not a full frustum/visual judgement.
    positions=[]; clearance_hits=[]; blocked=[]
    depsgraph=bpy.context.evaluated_depsgraph_get()
    for i in range(31):
        t=i/30; place_camera(t,True)
        origin=cam.location.copy()
        positions.append([round(v,4) for v in origin])
        for direction in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)):
            hit,loc,normal,index,obj,matrix=s.ray_cast(depsgraph,origin,Vector(direction),distance=.24)
            if hit: clearance_hits.append({'sample':i,'object':obj.name,'distance':round((loc-origin).length,4)})
        for target in (Vector((0,0,31)),Vector((0,0,64))):
            delta=target-origin
            hit,loc,normal,index,obj,matrix=s.ray_cast(depsgraph,origin,delta.normalized(),distance=delta.length)
            if hit and max(abs(loc.x),abs(loc.y))>10:
                blocked.append({'sample':i,'target':list(target),'object':obj.name,'location':list(loc)})
    report={'sample_count':len(positions),'camera_positions':positions,'clearance_radius':.24,
            'clearance_hits':clearance_hits,'tested_sightlines':len(positions)*2,'blocked_sightlines':blocked,
            'passed':not clearance_hits and not blocked}
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    (Path(output).parent/'camera-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('Street camera geometry:',len(positions),'samples;',len(clearance_hits),'clearance hits;',len(blocked),'blocked sightlines',flush=True)
    assert report['passed'], 'Street camera path clearance or sightline failed'
def render_sequence(output,count,street=False):
    folder=Path(output).parent/'frames'; folder.mkdir(parents=True,exist_ok=True)
    if not 2<=count<=60: raise ValueError('frame count must be 2..60')
    s.render.image_settings.file_format='WEBP'
    s.render.image_settings.quality=85
    names=[]
    for i in range(count):
        t=i/(count-1); place_camera(t,street)
        name=f'frame-{i:04d}.webp'; s.render.filepath=str(folder/name)
        bpy.ops.render.render(write_still=True); names.append(name)
        if i==0:
            s.render.image_settings.file_format='PNG'
            bpy.data.images['Render Result'].save_render(filepath=output, scene=s)
            s.render.image_settings.file_format='WEBP'
            s.render.image_settings.quality=85
    (folder/'manifest.json').write_text(json.dumps({'frames':names}),encoding='utf-8')
def render_blue_hour_shard(output,config_path,start,end):
    """A shard of the approved aerial path. All shards use identical scene/seed.
    PNG is an intermediate only, encoded with the v18 display-space filter later.
    start inclusive, end exclusive; no work outside the assigned frames.
    """
    config=json.loads(Path(config_path).read_text())
    count=config['frames']; samples=config['samples']
    assert count==60 and samples==96 and config['seed']==0 and config['width']==540 and config['height']==960
    assert config['preset']=='v18-blue-hour' and 0<=start<end<=count
    folder=Path(output).parent; folder.mkdir(parents=True,exist_ok=True)
    place_camera(0)
    blue_hour()
    s.cycles.samples=samples
    s.cycles.seed=config['seed']
    s.cycles.use_adaptive_sampling=False
    s.cycles.use_denoising=False # v18 approved still used no OIDN; same finish is applied offline.
    s.cycles.use_animated_seed=False
    s.render.use_persistent_data=True
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='8'
    s.render.resolution_x=config['width']; s.render.resolution_y=config['height']
    report={'config':config,'blender':bpy.app.version_string,'threads':s.render.threads,
            'samples':s.cycles.samples,'denoising':s.cycles.use_denoising,'seed':s.cycles.seed,
            'view_transform':s.view_settings.view_transform,'look':s.view_settings.look,
            'exposure':s.view_settings.exposure,'sun_energy':sun.data.energy,'frames':[]}
    # Once initialized, camera motion must not reset the v18 light/exposure.
    expected=(s.view_settings.exposure,sun.data.energy,tuple(sun.rotation_euler))
    for i in range(start,end):
        t=i/(count-1)
        place_camera(t,lighting=False)
        assert (s.view_settings.exposure,sun.data.energy,tuple(sun.rotation_euler))==expected
        name=f'frame-{i:04d}.png'; s.render.filepath=str(folder/name)
        began=time.monotonic(); bpy.ops.render.render(write_still=True)
        report['frames'].append({'index':i,'t':t,'file':name,'camera':[float(x) for x in cam.location],
                                 'rotation':[float(x) for x in cam.rotation_euler],
                                 'seconds':round(time.monotonic()-began,3),'bytes':(folder/name).stat().st_size})
        (folder/'render-info.json').write_text(json.dumps(report,indent=2))
        print(f"BLUE_HOUR_FRAME {i}/{count-1} {report['frames'][-1]['seconds']}s",flush=True)

if len(args)>1 and args[1]=='--blue-hour-sequence':
    render_blue_hour_shard(args[0],args[2],int(args[3]),int(args[4]))
elif len(args)>1 and args[1]=='--blue-hour':
    # A single still: count decisions and visual review precede any sequence.
    place_camera(.38)
    blue_hour()
    samples=int(args[2]) if len(args)>2 else 96
    if not 16<=samples<=256: raise ValueError('samples 16..256')
    s.cycles.samples=samples
    s.cycles.use_adaptive_sampling=False
    # Check the build's actual denoiser capability, not just version number.
    denoisers=s.cycles.bl_rna.properties['denoiser'].enum_items.keys()
    s.cycles.use_denoising='OPENIMAGEDENOISE' in denoisers and '--no-denoise' not in args
    if s.cycles.use_denoising: s.cycles.denoiser='OPENIMAGEDENOISE'
    print(f'BLUE_HOUR samples={samples} denoising={s.cycles.use_denoising} seed={s.cycles.seed}',flush=True)
    checkpoint('blue-hour start')
    bpy.ops.render.render(write_still=True)
    checkpoint('blue-hour complete')
    p=Path(args[0])
    s.render.image_settings.file_format='WEBP'; s.render.image_settings.quality=85
    bpy.data.images['Render Result'].save_render(filepath=str(p.with_suffix('.webp')),scene=s)
elif len(args)>1 and args[1]=='--check-street':
    validate_street_camera(args[0])
elif len(args)>1 and args[1] in ('--sequence','--street-sequence'):
    count=int(args[2]) if len(args)>2 else 5
    if args[1]=='--street-sequence': validate_street_camera(args[0])
    render_sequence(args[0],count,street=args[1]=='--street-sequence')
elif len(args)>1 and args[1]=='--street':
    place_camera(float(args[2]) if len(args)>2 else 0,True)
    checkpoint('street render start')
    bpy.ops.render.render(write_still=True)
    checkpoint('street render complete')
else:
    checkpoint('render start')
    bpy.ops.render.render(write_still=True)
    checkpoint('render complete')
