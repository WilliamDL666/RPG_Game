"""Build the piloted V01 on the actual Manny bind pose. Run in background Blender.
The .blend retains separate editable closed objects. The export uses one rigid
skin for draw calls. All dimensions are in centimetres before UE's 4x scale.
"""
from pathlib import Path
import sys, math, json, os
from math import sin, cos, pi, radians
import bpy, bmesh
from mathutils import Matrix, Vector as V
import numpy as np
root = Path(__file__).resolve().parents[1]
out = root/'SourceArt'/'Vanguard'
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=.01
bpy.ops.import_scene.fbx(filepath=str(root/'SourceArt/Toon/SKM_Manny.fbx'))
sc.render.fps=30;sc.render.fps_base=1.0
arm=next(o for o in sc.objects if o.type=='ARMATURE')
for ob in list(sc.objects):
    if ob!=arm: bpy.data.objects.remove(ob,do_unlink=True)
P={b.name:b.head_local.copy() for b in arm.data.bones}
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
def rot(axis,deg):return Matrix.Rotation(radians(deg),3,axis)
def point(a):return V(a)
def basis(z,up=Y):
    z=V(z).normalized()
    y=V(up)-z*z.dot(up)
    if y.length<.05:y=Z-z*z.z
    y.normalize()
    return Matrix((y.cross(z),y,z)).transposed()

# World-space hubs with local Y pointing aft. Extra siblings allow shell panels
# to travel individually while inherited locomotion stays on the Manny joints.
bpy.context.view_layer.objects.active=arm
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
hubs={}
def joint(k,parent,p):
    name='mech_'+k
    b=arm.data.edit_bones.new(name)
    b.parent=arm.data.edit_bones[parent]
    b.head=V(p); b.tail=V(p)+Y*2
    hubs[k]=V(p);P[name]=V(p)
    return name
cab=joint('cab','spine_05',(0,-6,131))
hatch=joint('hatch',cab,(0,-16,156))
seat=joint('seat',cab,(0,-9.5,124.5))
eye=joint('eye',cab,(0,-14,143.4))
head=joint('optics','head',(0,-1,167))
waist=joint('waist','spine_02',(0,0,109))
belt=joint('belt','pelvis',(0,-1,96))
back=joint('back','spine_05',(0,14,136))
for d,s in [('l',1),('r',-1)]:
    for part,parent,pt in [('cap','clavicle',(s*28,1,149)),('core','upperarm',P['upperarm_'+d]),
        ('bracer','lowerarm',P['lowerarm_'+d]),('palm','hand',P['hand_'+d]),
        ('femur','thigh',P['thigh_'+d]),('greave','calf',P['calf_'+d]),('boot','foot',P['foot_'+d]),
        ('pack','spine_05',(s*18,24,146)),('fan','spine_05',(s*22,25,151)),
        ('wing','spine_05',(s*31,29,153)),('tip','spine_05',(s*35,27,140)),
        ('tail','spine_05',(s*15,32,145)),('nose','spine_05',(s*17,-8,124))]:
        joint(part+'_'+d,parent+'_'+d if parent!='spine_05' else parent,pt)
bpy.ops.object.mode_set(mode='OBJECT')
# Paint atlas. Each surface family has a padded swatch, milled surface relief,
# brushed wear, painted edge chips and an independent packed ORM / emission mask.
palette=[
 ((199,204,207),.34,.36),((151,161,171),.46,.49),((69,79,90),.43,.64),
 ((32,39,46),.52,.72),((16,22,27),.65,.25),((157,170,180),.23,.91),
 ((239,113,30),.38,.34),((31,211,245),.24,.12),((247,164,47),.34,.22),
 ((21,51,64),.16,.67),((46,57,68),.83,.05),((239,240,236),.34,.23),
 ((57,126,150),.22,.4),((117,84,58),.38,.68),((15,19,22),.79,.15),((80,96,101),.46,.68)]
A,B,G,D,K,S,O,L,T,W,C,I,U,H,R,F=range(16)
def textures():
    N=512
    ar=np.zeros((4,N*4,N*4,4),dtype=np.float32);ar[:,:,:,3]=1
    rng=np.random.default_rng(391)
    y,x=np.mgrid[0:N,0:N].astype(np.float32)
    for i,(rgb,rough,metal) in enumerate(palette):
        n=rng.normal(size=x.shape).astype(np.float32)
        cloud=(np.sin(x/44+y/31)+np.sin(y/21-x/66)+np.sin(x/19+y/85))*.33
        edge=np.clip(1-np.minimum.reduce([x,y,N-x,N-y])/20,0,1)
        scratch=np.zeros_like(x)
        for _ in range(98):
            a,b=rng.integers(10,N-10,size=2)
            h=rng.integers(3,60)
            ix=np.arange(h)
            scratch[(b+ix*rng.normal()*.34).astype(int)%N,(a+ix)%N]=rng.uniform(.1,.6)
        wear=np.clip(scratch+edge*(n*.62+.35),0,1)
        color=np.array(rgb,dtype=float)/255
        factors=1+cloud*.019+n*.017+rng.normal(size=(N,1))*.01
        paint=color*factors[...,None]
        paint=paint*(1-wear[...,None])+np.array([.56,.59,.63])*wear[...,None]
        slopes=np.gradient(n*.013+scratch*.3+wear*.24)
        tile=ar[:,(i//4)*N:(i//4+1)*N,(i%4)*N:(i%4+1)*N,:3]
        tile[0]=paint
        tile[1]=np.stack((.5-slopes[1],.5+slopes[0],np.ones_like(x)),axis=-1)
        tile[2]=np.stack((.946+.05*cloud-.09*edge,rough+cloud*.068+n*.029-wear*.12,metal+wear*(.94-metal)),axis=-1)
        if i in (L,T,U):tile[3]=color*(1 if i!=U else .31)
    for i,suffix in enumerate(['D','N','ORM','E']):
        name='T_Vanguard_'+suffix
        img=bpy.data.images.new(name,4*N,4*N,alpha=False)
        img.colorspace_settings.name='Non-Color'
        img.pixels.foreach_set(ar[i].clip(0,1).ravel())
        img.file_format='PNG';img.filepath_raw=str(out/(name+'.png'));img.save()
        if i in (0,3):img.colorspace_settings.name='sRGB'
textures()
# The atlas above is the plain factory finish: put the hero's colours back on, from the same originals each time.
import subprocess
subprocess.run(['python',str(root/'Scripts/repaint_vanguard.py')],check=True)
for img in bpy.data.images:
    if img.name.startswith('T_Vanguard_'):img.source='FILE';img.reload()
paint=bpy.data.materials.new('Vanguard_Alloy');paint.use_nodes=True
nodes=paint.node_tree.nodes;link=paint.node_tree.links.new
pbr=nodes.get('Principled BSDF')
for i,suffix in enumerate(['D','N','ORM','E']):
    tex=nodes.new('ShaderNodeTexImage');tex.image=bpy.data.images['T_Vanguard_'+suffix];tex.location=(-700,400-i*290)
    if i==0:link(tex.outputs[0],pbr.inputs['Base Color'])
    if i==1:
        norm=nodes.new('ShaderNodeNormalMap');norm.location=(-360,50)
        link(tex.outputs[0],norm.inputs[1]);link(norm.outputs[0],pbr.inputs['Normal'])
    if i==2:
        sep=nodes.new('ShaderNodeSeparateColor');sep.location=(-340,-210)
        link(tex.outputs[0],sep.inputs[0]);link(sep.outputs[1],pbr.inputs['Roughness']);link(sep.outputs[2],pbr.inputs['Metallic'])
    if i==3:
        link(tex.outputs[0],pbr.inputs['Emission Color']);pbr.inputs['Emission Strength'].default_value=3.4
glass=bpy.data.materials.new('Vanguard_Canopy');glass.use_nodes=True
bs=glass.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.025,.14,.19,1);bs.inputs['Roughness'].default_value=.08
bs.inputs['Alpha'].default_value=.34;bs.inputs['Metallic'].default_value=.32
glass.diffuse_color=(.08,.43,.52,.32)
parts=[]
groups={}
total=0
def solid(label,bone,mat,verts,faces,bev=.16,steps=1):
    global total
    bm=bmesh.new()
    pts=[bm.verts.new(v) for v in verts]
    for f in faces:bm.faces.new([pts[i] for i in f])
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.normal_update()
    if bev:
        edges=[e for e in bm.edges if e.calc_face_angle(0)>.36]
        if edges:bmesh.ops.bevel(bm,geom=edges,offset=bev,segments=steps,affect='EDGES',clamp_overlap=True)
    bm.normal_update()
    if not all(e.is_manifold for e in bm.edges):raise ValueError((label,bone,'open edge'))
    uv=bm.loops.layers.uv.new('Paint')
    for f in bm.faces:
        ax=max(range(3),key=lambda i:abs(f.normal[i]))
        a,b=(ax+1)%3,(ax+2)%3
        lo=[min(v.co[j] for v in f.verts) for j in (a,b)]
        dim=[max(v.co[j] for v in f.verts)-w for j,w in zip((a,b),lo)]
        for l in f.loops:
            l[uv].uv=[(q+.02+.96*(l.vert.co[j]-w)/max(.0001,m))/4 for q,j,w,m in zip((mat%4,mat//4),(a,b),lo,dim)]
    if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    name=bone[5:]+'_'+label
    me=bpy.data.meshes.new(name);bm.to_mesh(me);bm.free()
    me.materials.append(glass if mat<0 else paint)
    ob=bpy.data.objects.new(name,me)
    if bone not in groups:
        c=bpy.data.collections.new(bone);sc.collection.children.link(c);groups[bone]=c
    groups[bone].objects.link(ob)
    ob.vertex_groups.new(name=bone).add(range(len(me.vertices)),1,'REPLACE')
    ob.color=tuple((v/255)**2.2 for v in palette[mat][0])+(1,) if mat>=0 else (.035,.25,.36,.35)
    total+=sum(len(f.vertices)-2 for f in me.polygons)
    parts.append(ob)
    return ob
def loft(label,bone,mat,rings,bev=.18,steps=1):
    n=len(rings[0]);h=len(rings)-1
    f=[list(range(n))[::-1],list(range(h*n,(h+1)*n))]
    for j in range(h):
        for i in range(n):
            a=j*n+i;b=j*n+(i+1)%n;f.append([a,b,b+n,a+n])
    return solid(label,bone,mat,[v for ring in rings for v in ring],f,bev,steps)
def shell(b,m,n,sections,bev=.38,cut=.26,origin=(0,0,0),r=None,steps=1):
    # z, centre x / y and full cross section widths at each break station
    ring=[(-1+cut,-1),(1-cut,-1),(1,-1+cut),(1,1-cut),(1-cut,1),(-1+cut,1),(-1,1-cut),(-1,-1+cut)]
    M=Matrix.Identity(3) if r is None else r
    return loft(n,b,m,[[V(origin)+M@V((x+a*w*.5,y+c*d*.5,z)) for a,c in ring] for z,x,y,w,d in sections],bev,steps)
def pad(b,m,n,p,size,bev=.18,r=None,cut=.16):
    x,y,z=size
    return shell(b,m,n,[(-z/2,0,0,x,y),(z/2,0,0,x,y)],bev,cut,p,r)
def slab(b,m,n,coords,delta,bev=.12):
    return loft(n,b,m,[list(map(V,coords)),[V(v)+V(delta) for v in coords]],bev)
def rod(b,m,n,a,c,r,seg=12,end=None,bev=0):
    a,c=V(a),V(c)
    M=basis(c-a)
    return loft(n,b,m,[[p+M@V((cos(2*pi*i/seg)*radius,sin(2*pi*i/seg)*radius,0)) for i in range(seg)] for p,radius in [(a,r),(c,end or r)]],bev)
def hub(b,p,axis,r,w):
    p=V(p);axis=V(axis).normalized()
    for radius,width,m in [(r,w,D),(.85*r,w+.9,G),(.66*r,w+1.5,K),(.55*r,w+1.9,S),(.43*r,w+2.1,D),(.18*r,w+2.3,F)]:
        rod(b,m,'Bearing',p-axis*width*.5,p+axis*width*.5,radius,20 if radius>2 else 10,bev=.085 if radius>3 else 0)
def line(b,m,n,p,q,w,d,bevel=.06):
    p,q=V(p),V(q)
    pad(b,m,n,(p+q)*.5,(w,d,(q-p).length),bevel,basis(q-p))
def rivet(b,p,axis=-Y,r=.55):
    p=V(p)
    rod(b,K,'Recess',p-axis*.32,p+axis*.04,r*1.24,10)
    rod(b,S,'Pin',p,p+axis*.09,r*.76,6)
def section(b,m,n,org,r,steps,bevel=.36):
    shell(b,m,n,steps,bevel,.37,org,r,2)


# Closed chest tub with a true cavity, upholstered seat and instrument cluster.
shell(cab,D,'Bulkhead',[(108,0,4,22,12),(128,0,5,39,16),(149,0,6,43,16),(157,0,4,32,12)],.52,steps=2)
shell(cab,G,'Sill',[(105,0,-9,23,22),(108,0,-12,28,34),(111,0,-12,31,36)],.42)
pad(cab,K,'Floor',(0,-14,111.3),(25,28,1.4))
pad(cab,G,'Header',(0,-6,155.7),(27,23,3.2))
pad(cab,T,'DomeLight',(0,-10,153.9),(9,1,.45),.05)
pad(seat,K,'Bucket',(0,-5.5,130),(15,5,25),.56,rot(X,-8),.34)
pad(seat,C,'Cushion',(0,-12,121.6),(15.5,15.5,3.8),.6)
pad(seat,C,'Headrest',(0,-6.2,143),(10.5,5,7.9),.6)
for i in range(5):pad(seat,C,'Upholstery',(0,-8.6+i*.3,125+i*2.88),(11.8,2.7,2.78),.26)
pad(cab,G,'Console',(0,-27.5,126),(21,4,8),.4,rot(X,-18))
pad(cab,K,'CentralDisplay',(0,-25.4,127),(6.1,.5,4.6),.13,rot(X,-18))
# Outer lower fascia and cockpit rotation reference.
pad(cab,D,'OuterInstrumentCase',(0,-29.6,126),(19,1,6.45),.19,rot(X,-18))
for i in range(5):
    pad(cab,G,'Defroster',(0,-30.9+i*.29,124.4+i*.94),(15,1.1,.45),.055)
pad(eye,K,'EyeReference',(0,-6,143.3),(.35,.35,.35),0)
for i in range(9):
    pad(cab,L if i<6 else T,'PowerCell',((i-4)*.55,-25,127),(.32,.25,1.9),0)
for s in [-1,1]:
    shell(cab,G,'Rail',[(109,s*12,-12,4,29),(129,s*17,-11,5,35),(140,s*18,-10,5,30),(154,s*11,-6,6,22)],.32)
    shell(cab,A,'Flank',[(110,s*13,-11,5,18),(124,s*18,-10,6.4,24),(141,s*20,-7,7,23),(154,s*13,-4,6,19)],.43,steps=2)
    pad(seat,K,'Armrest',(s*9.7,-13.5,125.8),(3.2,14,2.6),.28)
    rod(seat,S,'Stick',(s*9.7,-19,125.9),(s*9.5,-22.5,131.1),.73,14)
    pad(seat,D,'Grip',(s*9.5,-22.1,131.8),(2.45,2.6,4.9),.25,rot(X,16))
    pad(seat,T,'Hat',(s*9.5,-22.8,134.32),(1.25,1.3,.45),.04)
    pad(seat,G,'Pedal',(s*4.2,-24,114),(5,4,1),.2,rot(X,-24))
    pad(seat,K,'Bolster',(s*6.8,-8,132),(2.4,4.1,15),.35,rot(X,-9))
    pad(cab,D,'MFD',(s*7.8,-26,129.5),(8.6,2,6.6),.32,rot(X,-15))
    pad(cab,W,'LCD',(s*7.8,-25,129.7),(7.5,.2,5.65),.07,rot(X,-15))
    for i in range(6):
        pad(cab,U if i%3 else L,'Telemetry',(s*(5.6+i*.24),-24.44-i*.194,128+i*.76),
            (1.8+i*.43,.2,.23),0)
        pad(cab,L if i%3 else T,'Switch',(s*(7.8+2.54),-24.44-i*.194,128+i*.76),(.66,.3,.33),0)
    for i in range(5):
        pad(cab,T if i==3 else G,'Key',(s*(5+i*1.25),-24,125.8),(.9,1,.6),.06)
    rod(cab,S,'Hinge',(s*8,-16,156),(s*14,-16,156),1.65,18)
# Faceted bowed single lid, airtight pane and a raised rim following the same vertices.
levels=[(110,10,29,1.5),(116,12.4,31,2),(135,18.2,31,4.2),(145,16.9,27.5,4),(155,10.1,16,1)]
rows=[[V((w*k,-d+bulge*abs(k)**1.8,z)) for k in (-1,-.65,.65,1)] for z,w,d,bulge in levels]
verts=[v for row in rows for v in row]
vf=verts+[p+Y*.29 for p in verts]
faces=[]
for j in range(4):
    for k in range(3):
        a=j*4+k;f=[a,a+1,a+5,a+4]
        faces+=[f,[i+20 for i in f[::-1]]]
edge=[0,1,2,3,7,11,15,19,18,17,16,12,8,4]
for i,a in enumerate(edge):
    c=edge[(i+1)%len(edge)]
    faces.append((a,a+20,c+20,c))
    p,q=verts[a],verts[c];d=(q-p).normalized()*.42
    line(hatch,K,'Seal',p-d,q+d,2.55,2.2)
    line(hatch,B,'Rim',p-Y*.86-d,q-Y*.86+d,1.95,1.9,.16)
    line(hatch,S,'Trim',p-Y*1.84-d,q-Y*1.84+d,.58,.16,.035)
solid('Glass',hatch,-1,vf,faces,0)
for s in [-1,1]:
    a=V((s*11,-31,112.5));b=V((s*14,-32.6,120.1))
    line(hatch,D,'LatchBase',a,b,3.9,2)
    line(hatch,O,'Latch',a-Y*1.41,b-Y*1.41,2.6,1.35)
    for v in [a,b]:rivet(hatch,v-Y*2.1,-Y,.62)
    line(hatch,T,'Indicator',(s*12,-26,148.7),(s*14,-27,146.9),.55,1)
    pad(hatch,K,'Striker',(s*11,-15.7,155.9),(4.8,5.1,3.1),.21)
# Sensor visor, polygonal crown and cheek armor.
rod(head,D,'Neck',(0,1,153),(0,1,167),5.8,16)
shell(head,G,'Jaw',[(158,0,-3,8,9),(164,0,-3,15,17),(171,0,-1,16,17)],.42)
shell(head,A,'Crown',[(168,0,-2,17,20),(172,0,-1,18.2,21),(177,0,1,14,14),(178,0,1,11,11)],.45,steps=2)
shell(head,D,'Brow',[(164,0,-10,11,5),(167,0,-10,16.6,5),(169,0,-9,17,5)],.18)
pad(head,L,'Optics',(0,-12.53,166.7),(13.5,.88,1.28),.18)
for s in [-1,1]:
    hub(head,(s*8,0,167),X,3.6,2.8)
    line(head,B,'Cheek',(s*7,-8,166),(s*4,-10,161.3),2.3,3.8)
    rivet(head,(s*6.7,-11.7,170))
shell(belt,D,'Pelvic',[(85,0,-1,13,12),(95,0,0,35,23),(103,0,1,32,21)],.45,steps=2)
shell(belt,A,'Fauld',[(83,0,-10,7,6),(96,0,-13,14,7),(101,0,-11,12,7)],.38)
rod(waist,D,'Spinal',(0,0,96),(0,0,123),10,16)
for i in range(3):
    pad(waist,G,'Lamella',(0,-12-i*2.2,102+i*3.7),(22+i*2,5.5,3.4),.35,cut=.3)
pad(back,G,'Spine',(0,15,135),(26,13,43),.66,cut=.4)
for i in range(6):
    pad(back,B if i%3==0 else D,'Vertebra',(0,22,118+i*6.7),(14,4,6.4),.48)
    pad(back,K,'Inset',(0,24,118+i*6.7),(10,.6,3.4),.1)
    pad(back,U if i in (1,4) else G,'Fin',(0,24.43,118+i*6.7),(7,.4,1),0)


limbs={}
for d,s in [('l',1),('r',-1)]:
    def g(n):return 'mech_'+n+'_'+d
    def pt(n):return P[n+'_'+d]
    shoulder,elbow,wrist,hip,knee,ankle=[pt(k) for k in ('upperarm','lowerarm','hand','thigh','calf','foot')]
    b=g('cap')
    shell(b,D,'ShoulderYoke',[(137,27*s,2,17,20),(150,28*s,1,24,28),(159,27*s,1,15,22)],.65,steps=2)
    shell(b,A,'Pauldron',[(138,34*s,1,12,24),(143,32*s,0,21,30),(154,29*s,-1,24,28),
        (160,25*s,1,18,24),(161,24*s,1,13,17)],.59,.34,steps=2)
    face=[(21*s,-15.6,144),(33*s,-15.7,140.4),(42*s,-12.7,144.6),(39*s,-13.7,153.5),
          (32*s,-14.1,158.8),(21*s,-14.85,157.5),(18.7*s,-15.65,151)]
    slab(b,A,'Mantle',face,(0,3,0),.37)
    slab(b,O,'Slash',[(21*s,-16,157.6),(26.7*s,-16,158.1),(40*s,-14.8,144.6),(36.4*s,-15.4,142.1)],(0,1.38,0),.11)
    for j in range(3):pad(b,K,'Gills',(s*(31+j*1.4),-15.88,143.8+j*.4),(.68,.6,2.35),0,rot(Y,s*24))
    for x,z in ((21.5,148),(32,155.7),(34.3,143.2)):rivet(b,(s*x,-15.8,z))
    # Shoulder to forearm with elbow race and double shell.
    for part,a,q,sz in [('core',shoulder,elbow,7.25),('bracer',elbow,wrist,9.4),('femur',hip,knee,10),('greave',knee,ankle,10.8)]:
        b=g(part);M=basis(q-a);h=(q-a).length
        limbs[b]=M
        def local(x,y,t):return a+M@V((s*x,y,t))
        hub(b,a,X if part in ('greave','femur') else M@X,sz*.73,sz*1.75)
        rod(b,D,'Chassis',a,q,sz*.68,14)
        rod(b,S,'Actuator',local(3,sz*.65,h*.18),local(3,sz*.65,h*.87),1.22)
        rod(b,G,'Sleeve',local(3,sz*.65,h*.28),local(3,sz*.65,h*.63),1.83)
        section(b,A if part!='bracer' else B,'Cuirass',a,M,[
            (h*.17,0,0,sz*1.45,sz*1.4),(h*.28,0,0,sz*1.96,sz*2.08),
            (h*.56,0,-.9,sz*1.78,sz*2.1),(h*.8,0,-.6,sz*1.45,sz*1.56),
            (h*.87,0,0,sz*1.26,sz*1.13)])
        outer=s*(-1)
        section(b,A,'Shell',a,M,[
            (h*.31,outer*sz*.72,-.6,sz*.65,sz*1.84),
            (h*.49,outer*sz*.76,0,sz*.87,sz*2.04),
            (h*.81,outer*sz*.72,-.9,sz*.65,sz*1.53),
            (h*.88,outer*sz*.62,-1,sz*.38,sz*.91)])
        for j in range(3):
            pos=local(0,0,h*(.84+j*.039))
            rod(b,F if j==1 else D,'Cuff',pos,pos+M@Z*.99,sz*.74,14)
        for j in (.32,.71):rivet(b,local(-.23,-sz*(1.12 if j==.32 else 1.02),h*j),M@(-Y),.48)
        if part in ('greave','bracer'):
            section(b,G,'EnergyRail',a,M,[(h*.26,0,-sz,sz*1.08,3.9),(h*.55,0,-sz,sz*1.32,5.4),(h*.81,0,-sz*.77,sz*.66,4)])
            pad(b,K,'Channel',local(0,-sz-2.92,h*.49),(3.82,1.15,h*.38),.18,M)
            pad(b,L,'RunningLight',local(0,-sz-3.55,h*.49),(1.3,.35,h*.31),.12,M)
            for j in (-1,1):pad(b,A,'Inlay',local(j*2.4,-sz-2.77,h*.49),(.7,.78,h*.34),.1,M)
        if part=='femur':
            section(b,B,'ThighFront',a,M,[(11,0,-10,11,3),(17,0,-11,14,4),(30,0,-10,10,3),(33,0,-9,8,2)])
            section(b,A,'ThighPlate',a,M,[(11,0,-11,10,3),(17,0,-12,13,4),(27,0,-11,10,3),(29,0,-10,7,2)])
            pad(b,D,'ServiceLine',local(0,-13.8,19),(8,.77,1.16),.12,M)
            pad(b,O,'ServiceIndex',local(-2.5,-14.19,19),(2.2,.26,.76),.075,M)
        if part=='greave':
            section(b,A,'Kneecap',a,M,[(-6,0,-7,9,4),(-2,0,-9,13,7),(6,0,-10,12,6),(10,0,-10,8,4)])
            pad(b,O,'KneeMark',local(0,-12.81,1.4),(4.1,.8,1.35),.12,M)
            section(b,B,'HeelTurbine',a,M,[(9,0,8.4,14,7),(16,0,11,17,12),(31,0,11,15,11),(36,0,10,11,10)])
            pad(b,D,'Exhaust',local(0,16.58,22),(11,1.8,14),.22,M)
            for j in range(6):pad(b,F,'Louver',local(0,17.6,16.5+j*2.2),(9.5,1.5,.95),.08,M@rot(X,18))
            pad(b,O,'Lip',local(0,17.1,14.9),(11.4,1.3,1.2),.1,M)
    b=g('palm');mp=basis(pt('middle_01')-wrist)
    limbs[b]=mp
    rod(b,G,'Wrist',wrist,wrist+mp@Z*3,5.66,14)
    pad(b,D,'Palm',wrist+mp@Z*6,(6.1,11.6,10),.54,mp)
    pad(b,A,'Gauntlet',wrist+mp@V((-s*2.77,0,5)),(2.7,10.7,8.9),.32,mp)
    for j in range(4):
        start=wrist+mp@V((0,(j-1.5)*2.8,10))
        for k in range(3):
            tip=start+mp@V((s*(.32+k*.52),0,3.2-.35*k-.16*abs(j-1)))
            line(b,G if k<2 else B,'Digit',start,tip,2.34,2.26,.18)
            rod(b,K,'Knuckle',start+mp@Y*1.31,start-mp@Y*1.31,1.24,8)
            start=tip
    line(b,G,'Thumb',wrist+mp@V((0,-5,4)),wrist+mp@V((s*3,-8,11)),3.2,3.1)
    b=g('boot')
    def foot(x,y,z):return V((ankle.x+x*s,ankle.y+y,z))
    hub(b,ankle,X,5.52,17)
    pad(b,K,'Outsole',foot(0,-5,1.55),(18.6,33,3.1),.5,cut=.34)
    for j in range(5):pad(b,D,'Tread',foot(0,-16+j*5.55,2.4),(19.2,3.6,3.4),.23)
    for j in (-1,1):
        shell(b,A,'Toe',[(3,0,0,8.6,20),(6.4,0,.6,8.6,19),(11.7,0,5.3,7.4,9.3)],.41,.28,foot(j*4.6,-11,0),steps=2)
        pad(b,G,'AnkleFlange',foot(j*8.8,1.4,8),(3,12,11),.51)
    pad(b,B,'Heel',foot(0,7,6),(16,10,9),.49,cut=.41)
    pad(b,O,'ToeMarker',foot(0,-19,5.8),(1.5,5,.89),.1)
    shell(belt,B,'HipArmor',[(89,s*18,0,5.6,15),(98,s*18.6,0,9,22),(104,s*16,0,7,20)],.42)


    b=g('pack')
    shell(b,G,'Nacelle',[(110,17*s,25,14,16),(129,17*s,23,18,23),(160,17*s,23,16,21),
        (177,17*s,26,13,16),(182,17*s,27,10,10)],.68,.35,steps=2)
    shell(b,A,'OuterCasing',[(118,17*s,32,13,6),(137,17*s,32,17,10),(166,17*s,32,14,8),(178,17*s,29,12,9)],.44)
    pad(b,K,'Cooling',(17*s,36.2,145),(10,2,32),.43)
    for i in range(9):
        pad(b,B if i!=7 else L,'Slat',(17*s,37.5,132+i*3.3),(8.75,2,1.42),.09,rot(X,-26))
    rod(b,K,'Bell',(17*s,25,106),(17*s,25,116),7.7,20,6.4,.16)
    for j in range(3):rod(b,G,'NozzleBand',(17*s,25,106+j*2.6),(17*s,25,108+j*2.6),8.1-j*.33,18)
    rod(b,U,'Glow',(17*s,25,105.7),(17*s,25,106.5),6.7,20)
    rod(b,D,'Recess',(17*s,25,105.45),(17*s,25,106.5),5.8,20)
    rod(b,L,'Core',(17*s,25,105.24),(17*s,25,106.5),3.6,20)
    pad(b,O,'Band',(17*s,35.46,123),(11,1,1.67),.12)
    # Folded leaves run down the back. Design them in their deployed plane.
    b=g('fan');f=P[b];fold=rot(Y,s*90)
    def fan(x,y,z):return f+fold@V((s*x,y,z))
    for r,z0,z1,m in [(19,-3.8,3.8,B),(18.4,-3,4.1,A),(16.3,-3,4.4,G),(15.45,-3,4.6,K),(14.6,-2,4.73,D)]:
        rod(b,m,'Duct',fan(0,0,z0),fan(0,0,z1),r,32,bev=.12)
    for i in range(16):
        rad=rot(Z,i*22.5)
        vane=[f+fold@rad@V((x,y,z)) for x,y,z in [(3,-.4,4.85),(14.15,-2.5,4.85),(14.15,1.48,5.74),(3.2,1.2,5.74)]]
        slab(b,S,'Vane',vane,fold@(-.43*Z),.06)
    for r,z,m in [(4.7,6.3,G),(3.2,6.65,O),(2.78,7,S)]:
        rod(b,m,'Spinner',fan(0,0,3),fan(0,0,z),r,16,r*.83)
    for k in range(10):
        t=k*pi/5
        rivet(b,fan(17.2*cos(t),17.2*sin(t),4.14),fold@Z,.41)
    for tag,poly,material in [
        ('wing',[(-6,-23),(6,-23),(37,-3),(42,15),(16,23),(-6,23)],A),
        ('tip',[(0,-11),(24,2),(38,12),(41,18),(38,21),(3,20)],A),
        ('nose',[(-8,-24),(1,-21),(9,-10),(10,15),(6,24),(-7,25)],A),
        ('tail',[(0,0),(0,25),(20,32),(21,26),(14,14)],B)]:
        b=g(tag)
        orig=P[b]
        mtx=rot(X,88) if tag=='nose' else fold if tag!='tail' else rot(Y,s*90)
        def pane(coords,low,high,m,name):
            slab(b,m,name,[orig+mtx@V((s*x,y,low)) for x,y in coords],mtx@Z*(high-low),.13)
        if tag=='nose':
            mtx=rot(Z,-s*90)@rot(X,90)
        pane(poly,-2,2,material,'Airfoil')
        if tag=='wing':
            pane([(-5,-20),(4,-20),(32,-3),(25,-4),(3,-15),(-5,-15)],2,2.36,G,'Edge')
            pane([(4,16),(38,9),(39,14),(15,22),(4,22)],2,2.43,B,'Flap')
            pane([(13,1),(28,5),(27,7),(14,5)],2,2.41,D,'LightWell')
            pane([(15,2.26),(27,5.5),(26,6),(15,3.4)],2.41,2.58,L,'Nav')
        if tag=='tip':
            pane([(22,1.6),(37.9,12),(40,18),(38,21),(32,21)],2,2.5,O,'TipStripe')
            pane([(5,16),(28,16),(31,20),(4,20)],2,2.5,G,'Flap')
        if tag=='nose':
            pane([(-7,-22),(-4,-21),(-3,23),(-6,24)],2,2.5,G,'Strip')
            pane([(-2,-14),(1,-14),(1,5),(-2,2)],2,2.6,O,'Mark')
        if tag=='tail':
            pane([(8,8),(20,26),(19,30),(7,18)],2,2.4,D,'Fin')
            pane([(13,18),(18,25),(18,28),(13,21)],2.4,2.7,L,'Edge')
# Field equipment: everything that breaks up the outline. It rides on the same hubs, so it folds with the frame.
slab(head,O,'Crest',[(-.8,-11.5,171),(-.8,-3,179.5),(-.8,11,187),(-.8,7,178)],(1.6,0,0),.14)
for d,s in [('l',1),('r',-1)]:
    def g(n):return 'mech_'+n+'_'+d
    slab(head,A,'SensorFin',[(s*9,-6,168.5),(s*9,-3,173),(s*12.4,17,190),(s*12,15,182),(s*9.6,5,169)],(s*1.2,0,0),.16)
    slab(head,L,'FinLight',[(s*10.35,-2,170.6),(s*10.35,-1,172.3),(s*12.8,11.6,182.6),(s*12.6,10.8,180.4)],(s*.5,0,0),.04)
    pad(cab,G,'CollarBase',(s*13.5,1,160),(9.5,17,4),.5,rot(Y,s*18),.3)
    pad(cab,A,'Collar',(s*14.5,0,162.6),(8.4,15,3.6),.45,rot(Y,s*18),.3)
    pad(cab,D,'IntakeFrame',(s*21.4,-18.6,144),(6.8,4.6,12.4),.4,cut=.24)
    pad(cab,K,'Intake',(s*21.4,-20.8,144),(5,.7,10.2),.12)
    for j in range(4):pad(cab,S,'IntakeVane',(s*21.4,-21.2,140.4+j*2.4),(4.9,1.1,.5),.06,rot(X,24))
    pad(cab,L,'IntakeGlow',(s*21.4,-20.95,138.9),(4.4,.6,.5),0)
    # Shoulder launcher: six open tubes facing forward.
    b=g('cap')
    rod(b,D,'PodPost',(s*32,8,157),(s*33,8,166),3.4,14)
    pad(b,G,'PodCradle',(s*33.5,8,165.4),(13,15,3),.35)
    pad(b,A,'Pod',(s*33.5,8.5,172.4),(17.5,12.5,20),.7,rot(X,90),.2)
    pad(b,D,'PodFace',(s*33.5,-1.8,172.4),(15.4,10.6,1.6),.25,rot(X,90),.2)
    pad(b,O,'PodBand',(s*33.5,14,172.4),(17.9,12.9,2.2),.2,rot(X,90),.2)
    for i in range(3):
        for j in range(2):
            x,z=s*33.5+(i-1)*4.7,170+j*4.7
            rod(b,S,'TubeLip',(x,-3.4,z),(x,-1.8,z),2.05,14)
            rod(b,K,'Tube',(x,-3.55,z),(x,-1.8,z),1.62,14)
            rod(b,T,'Seeker',(x,-3.65,z),(x,-2.4,z),.62,10)
    # Forearm cannon along the outside of the bracer.
    b=g('bracer');M=limbs[b];a=P['lowerarm_'+d];h=(P['hand_'+d]-a).length;o=-s
    def at(x,y,t):return a+M@V((o*x,y,h*t))
    section(b,G,'GunMount',a,M,[(h*.2,o*10.5,0,7,8),(h*.32,o*12,0,9,11),(h*.66,o*12,0,9,10),(h*.76,o*11.6,0,6,7)])
    section(b,A,'GunCowl',a,M,[(h*.26,o*14.6,0,5,8),(h*.36,o*15.6,0,5.4,10),(h*.6,o*15.6,0,5.4,9),(h*.7,o*14.6,0,4,6)])
    rod(b,D,'Barrel',at(12.6,0,.7),at(12.6,0,1.32),2.5,16)
    for t in (.84,.95,1.06):rod(b,S,'CoolingRing',at(12.6,0,t),at(12.6,0,t+.035),3.05,16)
    rod(b,G,'Muzzle',at(12.6,0,1.26),at(12.6,0,1.42),3.3,16,3.7,.12)
    rod(b,K,'Bore',at(12.6,0,1.42),at(12.6,0,1.426),2.7,16)
    rod(b,L,'BoreGlow',at(12.6,0,1.424),at(12.6,0,1.432),1.7,16)
    pad(b,L,'GunCharge',at(18.4,0,.48),(.5,2,h*.2),.06,M)
    # Hanging skirts over the hips.
    pad(belt,G,'SkirtHinge',(s*24.5,0,99),(3.6,15,4),.3)
    pad(belt,A,'SideSkirt',(s*27,0,87.5),(2.8,18,21),.5,rot(Y,-s*9),.3)
    pad(belt,B,'SkirtInset',(s*28.6,0,87.2),(.9,12.4,14),.2,rot(Y,-s*9),.25)
    pad(belt,O,'SkirtMark',(s*28.1,0,95.2),(1.2,11,1.5),.1,rot(Y,-s*9))
    pad(belt,A,'FrontSkirt',(s*12.6,-15.4,90.5),(11,2.4,15),.45,rot(X,-7),.24)
    pad(belt,D,'FrontInset',(s*12.6,-16.8,90.6),(6.6,.8,9),.16,rot(X,-7),.2)
    pad(belt,L,'SkirtLight',(s*12.6,-17.2,90.7),(1,.5,7),.05,rot(X,-7))
    # Calf stabilisers and toe claws.
    b=g('greave');M=limbs[b];a=P['calf_'+d];h=(P['foot_'+d]-a).length
    def calf(x,y,t):return a+M@V((o*x,y,h*t))
    slab(b,B,'CalfFin',[calf(9,5,.18),calf(9.6,17,.02),calf(11,26,.1),calf(10.4,17,.62),calf(9,6,.7)],M@V((o*1.5,0,0)),.18)
    slab(b,O,'FinTip',[calf(10.2,19.4,.02),calf(10.7,25.4,.085),calf(10.6,23.2,.2),calf(10.2,18.2,.14)],M@V((o*1.9,0,0)),.1)
    b=g('boot');ankle=P['foot_'+d]
    for j in (-1,0,1):
        claw=V((ankle.x+j*5.6*s,ankle.y-20,4.4))
        line(b,G,'ClawRoot',claw+Y*4,claw,3.4,3.8,.2)
        line(b,S,'Claw',claw,claw+V((0,-5.6,-3)),2.2,2.4,.16)
print('Vanguard',len(parts),'closed solids',total,'triangles',len(hubs),'hubs',flush=True)
assert total<=190000
for ob in parts:
    ob.parent=arm
    ob.modifiers.new('Rigid','ARMATURE').object=arm
    assert all(len(v.groups)==1 and v.groups[0].weight==1 for v in ob.data.vertices)
arm.hide_render=True


# Mechanical animation in Blender. All transforms are rigid with a fixed scale.
def smooth(t,lo=0,hi=1):
    u=min(max((t-lo)/(hi-lo),0),1)
    return u*u*(3-2*u)
def machine(t,lid=0):
    def move(k,q,r,u,lift=(0,0,0)):
        b=arm.pose.bones['mech_'+k]
        b.location=(V(q)-hubs[k])*u+V(lift)*sin(u*pi)
        b.rotation_quaternion=Matrix.Identity(3).to_quaternion().slerp(r.to_quaternion(),u)
    move('hatch',hubs['hatch'],rot(X,-105),lid)
    c=smooth(t,.08,.73)
    move('cab',(0,-38,102),rot(X,-28),c,(0,-7,5))
    move('optics',(0,-6,106),rot(X,-34),smooth(t,0,.67),(0,0,-9))
    move('back',(0,20,108),rot(X,90),smooth(t,.21,.7))
    move('waist',(0,-4,95),rot(X,90),smooth(t,.14,.67))
    move('belt',(0,9,98),rot(X,90),smooth(t,.16,.66),(0,0,-9))
    for d,s in [('l',1),('r',-1)]:
        def pose(k,xyz,r,a,b,lift=(0,0,0)):
            move(k+'_'+d,xyz,r,smooth(t,a,b),lift)
        pose('pack',(s*15,40,112),rot(X,90),.17,.72,(s*2,23,0))
        pose('fan',(s*45,10,107),rot(Y,-90*s),.55,.91,(s*5,0,11))
        pose('wing',(s*59,10,105),rot(Y,-90*s),.47,.93,(s*21,0,38))
        pose('tip',(s*91,10,104),rot(Y,-90*s),.59,1,(s*11,2,27))
        pose('tail',(s*15,50,119),rot(Y,-s*167),.68,.94)
        pose('cap',(s*24,-19,109),rot(X,-52),.14,.73,(s*5,0,13))
        nose=rot(Z,-s*90)@rot(X,90)
        pose('nose',(s*7.5,-66,94),rot(X,9)@nose.inverted(),.23,.82,(s*10,-14,-21))
        for name,x,y,z,start,end,lift in [
            ('core',22,-21,97,.07,.58,(13,4,-19)),('bracer',32,-13,96,.12,.62,(14,2,-12)),
            ('palm',28,10,97,.04,.55,(8,12,3)),('femur',13,5,97,.17,.66,(0,-17,-16)),
            ('greave',16,34,93,.18,.78,(0,2,-16)),('boot',16,68,91,.22,.76,(3,35,0))]:
            # Align each limb's long axis aft; let the hands disappear into fairings.
            if name=='boot':dest=rot(X,90)
            else:
                local=limbs['mech_'+name+'_'+d]
                dest=basis(Y,Z)@local.inverted()
                if name=='bracer':dest=rot(Y,-90*s)@dest
            pose(name,(s*x,y,z),dest,start,end,(s*lift[0],lift[1],lift[2]))
# Rotate Manny joints about their actual pivots (no length keys / stretched limbs).
def limb(name,target,k,parent=None):
    bone=arm.pose.bones[name]
    aim=(P[target]-P[name]).normalized()
    delta=aim.rotation_difference(V(k).normalized())
    rest=arm.data.bones[name].matrix_local.to_quaternion()
    bone.rotation_quaternion=rest.inverted()@(parent.inverted()@delta if parent else delta)@rest
    return delta
def pilot(u):
    for d,s in [('l',1),('r',-1)]:
        def aim(tag,end,delta,parent=None):
            return limb(tag+'_'+d,end+'_'+d,delta) if parent is None else limb(tag+'_'+d,end+'_'+d,delta,parent)
        a=aim('thigh','calf',(s*.11,-.96,-.26))
        q=aim('calf','foot',(s*.06,-.21,-1),a)
        aim('foot','ball',(s*.08,-1,-.33),q)
        a=aim('upperarm','lowerarm',(s*.44,-.51,-.81))
        q=aim('lowerarm','hand',(s*.05,-1,.22),a)
        aim('hand','middle_01',(0,-.7,.42),q)
def reset():
    for bone in arm.pose.bones:bone.matrix_basis=Matrix.Identity(4)
def clip(name,frames,pose,interval=4):
    reset()
    arm.animation_data_create()
    act=bpy.data.actions.new(name);act.use_fake_user=True
    arm.animation_data.action=act
    sc.frame_start=1;sc.frame_end=frames+1
    for i in sorted(set([0,frames]+list(range(0,frames,interval)))):
        pose(i/frames)
        for b in arm.pose.bones:
            if b.name.startswith('mech_') or b.name.startswith(('upperarm_','lowerarm_','hand_','thigh_','calf_','foot_','spine_','neck_','head','pelvis')):
                for attr in ('location','rotation_quaternion'):b.keyframe_insert(attr,frame=i+1,group=b.name)
    sc.frame_set(1)
    arm.animation_data.action=None
    reset()
    return (name,act,frames)
clips=[clip('Mech_HatchOpen',18,lambda t:machine(0,smooth(t)),2),
       clip('Mech_HatchClose',18,lambda t:machine(0,1-smooth(t)),2),
       clip('Mech_TransformToVehicle',48,machine,2),
       clip('Mech_TransformToRobot',48,lambda t:machine(1-t),2),
       clip('Mech_Cruise',6,lambda t:machine(1)),
       clip('Pilot_Sit',6,pilot)]


# Upper arm and forearm world directions at release, in Manny bind space.
# Each cast poses both sides separately and rolls in/out with a knee bend.
casts = {
    'WebPull': ((.44,-.58,-.7),(-.32,-.98,.4),(-.14,-1,.08),(0,-1,.22),-12,0),
    'WebDash': ((.25,.5,-1),(.22,-.94,.02),(.05,-1,.42),(-.05,-1,.16),16,.16),
    'WebBind': ((.72,-1,.16),(-.2,-1,-.16),(.72,-1,.16),(-.2,-1,-.16),0,.18),
    'WebBurst': ((1,.1,.05),(1,-.32,.35),(1,.1,.05),(1,-.32,.35),0,.08),
    'TimeStop': ((.72,.1,-.8),(-.28,-.7,-.7),(.3,-.6,.72),(-.28,-.25,1),-20,-.12),
    'TitanForm': ((1,.22,-.46),(-.18,-.26,1),(1,.22,-.46),(-.18,-.26,1),0,.28),
    'MechArmor': ((.65,.14,-1),(.25,-1,-.37),(.45,-.26,1),(.05,-.5,1),22,-.12),
    'EnergyDisc': ((.95,.18,-.5),(.48,-.67,-.65),(.55,-1,.12),(-.42,-1,.11),-32,.19),
    'Shockwave': ((1,.63,-.28),(.4,-1,-.56),(.12,-.32,-1),(-.22,-.52,-1),-24,.68),
    'Blink': ((.54,.51,-1),(.09,.5,-1),(.22,-.93,-.31),(-.23,-.64,.96),-26,.43),
    'Repulsor': ((.73,.27,-1),(-.25,-.94,.3),(.12,-1,.1),(-.1,-1,.09),-15,.08),
    'Telekinesis': ((.71,-.69,.05),(-.27,-.53,.8),(.39,-1,.04),(-.23,-.83,.56),-9,-.08),
    'FreeFlight': ((.44,.32,-1),(.29,.34,-1),(.44,.32,-1),(.29,.34,-1),0,-.11),
    'GravityWell': ((.72,-1,.59),(-.56,-.76,.64),(.72,-1,.59),(-.56,-.76,.64),0,.22),
}
def cast(key,t):
    loop=key=='FreeFlight'
    w=1 if loop else smooth(t,0,.31)*(1-smooth(t,.55,.82))
    prep=sin(pi*min(t/.28,1)) if not loop else 0
    pose=casts[key]
    upper=(rot(Z,w*pose[4])@rot(X,w*pose[5]*57-6*prep)).to_quaternion()
    spine=arm.data.bones['spine_01'].matrix_local.to_quaternion()
    arm.pose.bones['spine_01'].rotation_quaternion=spine.inverted()@upper@spine
    neck=arm.data.bones['neck_01'].matrix_local.to_quaternion()
    arm.pose.bones['neck_01'].rotation_quaternion=neck.inverted()@upper.inverted()@neck
    crouch=0 if loop else (.18+max(0,pose[5])*.92)*w+.25*prep
    bp=arm.pose.bones['pelvis']
    bp.location=bp.bone.matrix_local.to_quaternion().inverted()@V((0,6*crouch,-39*crouch*crouch))
    for j,(d,s) in enumerate([('l',1),('r',-1)]):
        def aim(name,to,vec,parent=None):
            return limb(name+'_'+d,to+'_'+d,vec,parent)
        a,b=pose[2*j:2*j+2]
        def arm_dir(to,start):
            x,y,z=V(start).normalized().lerp(V(to).normalized(),w)
            return (s*x,y,z)
        q=aim('upperarm','lowerarm',arm_dir(a,(.25+.27*prep,.13+.41*prep,-1)),upper)
        r=aim('lowerarm','hand',arm_dir(b,(.08,-.42,-1+1.3*prep)),q)
        hand=(b[0],b[1],.97) if key in ['Repulsor','Telekinesis','GravityWell'] else b
        aim('hand','middle_01',arm_dir(hand,(.05,-.35,-1)),r)
        lift=(.46+.08*sin(t*2*pi)) if loop and j==1 else crouch
        q=aim('thigh','calf',(.14*s,-lift+.15*w*s,-1))
        r=aim('calf','foot',(.11*s,lift+.15*w*s,-1),q)
        aim('foot','ball',(.13*s,-1,-.91 if loop else -.35),r)
for key in casts:
    clips.append(clip('Cast_'+key,30 if key=='FreeFlight' else (15 if key=='TitanForm' else 21),
                      lambda t:cast(key,t),2))

# Save the editable version first. The combined skin is made only in the
# transient export scene, without welding any coincident vertices.
arm.animation_data.action=clips[2][1]
sc.frame_start=1;sc.frame_end=49;sc.frame_set(1)
for img in bpy.data.images:
    if img.name.startswith('T_Vanguard'):img.filepath='//'+Path(img.filepath).name
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Vanguard.blend'),relative_remap=False)
arm.animation_data.action=None;reset()
bpy.ops.object.select_all(action='DESELECT')
for ob in parts:ob.select_set(True)
bpy.context.view_layer.objects.active=parts[0]
bpy.ops.object.join()
body=parts[0];body.name=body.data.name='SKM_Vanguard'
arm.select_set(True);arm.hide_render=False
def export(name,animation):
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,
        object_types={'ARMATURE'} if animation else {'ARMATURE','MESH'},apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',add_leaf_bones=False,bake_anim=animation,
        bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,bake_anim_use_all_actions=False,
        bake_anim_simplify_factor=0.0,use_mesh_modifiers=False,mesh_smooth_type='EDGE')
export('SKM_Vanguard',False)
for name,act,count in ([] if '--mesh-only' in sys.argv else clips):
    arm.animation_data.action=act
    sc.frame_end=count+1;sc.frame_set(1)
    export(name,True)
    arm.animation_data.action=None;reset()
if '--preview' not in sys.argv: print('Completed export')
else:
    # Render against an empty studio for checking the articulated silhouettes.
    sc.render.engine='CYCLES';sc.cycles.samples=5;sc.cycles.use_denoising=True
    sc.render.resolution_x=900;sc.render.resolution_y=840
    sc.world=bpy.data.worlds.new('Hangar');sc.world.use_nodes=True
    sc.world.node_tree.nodes.get('Background').inputs[0].default_value=(.24,.28,.34,1)
    for i,pos in enumerate([(-215,-273,385),(178,-110,217),(44,177,362)]):
        lamp=bpy.data.lights.new('Area','AREA');lamp.energy=[700000,300000,1200000][i];lamp.shape='DISK';lamp.size=164
        ob=bpy.data.objects.new('Area',lamp);sc.collection.objects.link(ob);ob.location=pos
        ob.rotation_euler=(V((0,0,105))-ob.location).to_track_quat('-Z','Y').to_euler()
    cam=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));sc.collection.objects.link(cam)
    sc.camera=cam;cam.data.type='ORTHO'
    for name,pos,target,span,index,frame in [
        ('Front',(108,-480,169),(0,0,92),220,2,1),('Open',(-211,-392,175),(0,-8,134),136,0,19),
        ('Half',(300,-270,207),(0,0,107),230,2,26),('Jet',(176,-345,390),(0,0,102),298,2,49),
        ('Back',(215,426,189),(0,0,92),222,2,1),('Side',(420,-60,150),(0,0,92),220,2,1)]:
        arm.animation_data.action=clips[index][1];sc.frame_set(frame)
        cam.data.ortho_scale=span;cam.location=pos
        cam.rotation_euler=(V(target)-cam.location).to_track_quat('-Z','Y').to_euler()
        sc.render.filepath=str(root/'Saved'/('VTOL_'+name+'.png'))
        bpy.ops.render.render(write_still=True)
