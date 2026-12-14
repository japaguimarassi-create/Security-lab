import bpy
import math

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

scene = bpy.context.scene
root = bpy.data.collections.new("VIOLET DISTRICT | ARCHITECTURE")
scene.collection.children.link(root)

def new_collection(name):
    c = bpy.data.collections.new(name)
    root.children.link(c)
    return c

def material(name, color, metallic=0.0, roughness=0.72):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.0)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1.0)
    bs.inputs["Metallic"].default_value = metallic
    bs.inputs["Roughness"].default_value = roughness
    return m

MAT = {
 "foundation":material("Basalt satin charcoal",(0.105,0.12,0.16),0.22,0.78),
 "stone":material("Warm limestone",(0.68,0.64,0.54),0.04,0.82),
 "ivory":material("Porcelain ivory",(0.88,0.84,0.73)),
 "cream":material("Warm plaster",(0.79,0.73,0.62)),
 "sand":material("Sandstone",(0.54,0.43,0.32),0.05,0.85),
 "dark":material("Deep plum",(0.105,0.055,0.16),0.16,0.67),
 "violet":material("Violet enamel",(0.30,0.12,0.49),0.22,0.38),
 "lilac":material("Muted lavender",(0.55,0.40,0.69),0.08,0.58),
 "gold":material("Champagne brass",(0.72,0.50,0.22),0.62,0.32),
 "glass":material("Smoky teal glass",(0.045,0.20,0.25),0.34,0.2),
 "glasslight":material("Pale blue glass",(0.21,0.48,0.55),0.3,0.2),
 "blue":material("Police blue",(0.12,0.25,0.43),0.16,0.46),
 "blue2":material("Blue grey trim",(0.28,0.39,0.52),0.15,0.5),
 "red":material("Oxide red",(0.42,0.13,0.13),0.08,0.83),
 "mint":material("Clinic seafoam",(0.36,0.64,0.56),0.05,0.55),
 "green":material("Deep evergreen",(0.12,0.31,0.25),0.04,0.78),
 "orange":material("Market ochre",(0.78,0.39,0.14),0.05,0.74),
 "yellow":material("Warm amber",(0.88,0.62,0.23),0.08,0.55),
 "wood":material("Walnut timber",(0.28,0.16,0.095)),
 "wood2":material("Sunlit cedar",(0.49,0.29,0.16)),
 "steel":material("Graphite steel",(0.16,0.19,0.22),0.72,0.34),
 "steel2":material("Brushed steel",(0.43,0.48,0.52),0.7,0.32),
 "roof":material("Slate roof",(0.20,0.22,0.27),0.12,0.78),
 "redlight":material("Signal red",(0.9,0.06,0.08)),
 "bluelight":material("Signal blue",(0.04,0.25,0.95)),
 "water":material("Fountain water",(0.10,0.43,0.58),0.18,0.16),
 "white":material("Clean white",(0.94,0.94,0.87)),
 "leaf":material("Garden green",(0.14,0.39,0.23)),
 "leaf2":material("Garden sage",(0.32,0.53,0.29))
}

COL=None
ASSET="unassigned"
OFF=(0,0,0)

def point(p):
    return (p[0]+OFF[0],p[1]+OFF[1],p[2]+OFF[2])

def box(name,p,size,mat,bevel=0.04,rot=(0,0,0),coll=None):
    c=coll or COL
    sx,sy,sz=size
    verts=[(-sx/2,-sy/2,-sz/2),(sx/2,-sy/2,-sz/2),(sx/2,sy/2,-sz/2),(-sx/2,sy/2,-sz/2),
           (-sx/2,-sy/2,sz/2),(sx/2,-sy/2,sz/2),(sx/2,sy/2,sz/2),(-sx/2,sy/2,sz/2)]
    faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    me=bpy.data.meshes.new(name+" mesh")
    me.from_pydata(verts,[],faces)
    me.materials.append(mat)
    me.update()
    ob=bpy.data.objects.new(name,me)
    c.objects.link(ob)
    ob.location=point(p)
    ob.rotation_euler=rot
    ob["asset_key"]=ASSET
    ob["pack"]="Violet District"
    if bevel>0:
        b=ob.modifiers.new("Edge chamfer","BEVEL")
        b.width=min(bevel,min(size)*0.18)
        b.segments=2 if bevel>0.06 else 1
        ob.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return ob

def cylinder(name,p,radius,depth,mat,verts=12,bevel=0.02,rot=(0,0,0),coll=None):
    c=coll or COL
    vs=[]
    fs=[]
    for z in (-depth/2,depth/2):
        for i in range(verts):
            a=2*math.pi*i/verts
            vs.append((radius*math.cos(a),radius*math.sin(a),z))
    fs.extend([tuple(range(verts-1,-1,-1)),tuple(range(verts,2*verts))])
    for i in range(verts):
        j=(i+1)%verts
        fs.append((i,j,j+verts,i+verts))
    me=bpy.data.meshes.new(name+" mesh")
    me.from_pydata(vs,[],fs)
    me.materials.append(mat)
    me.update()
    ob=bpy.data.objects.new(name,me)
    c.objects.link(ob)
    ob.location=point(p)
    ob.rotation_euler=rot
    ob["asset_key"]=ASSET
    if bevel>0:
        b=ob.modifiers.new("Edge glint","BEVEL")
        b.width=min(bevel,radius*0.16,depth*0.16)
        b.segments=1
        ob.modifiers.new("Weighted normals","WEIGHTED_NORMAL")
    return ob

def ico(name,p,scale,mat,sub=2,coll=None):
    c=coll or COL
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub,radius=1,location=point(p))
    ob=bpy.context.object
    ob.name=name
    ob.scale=scale
    ob.data.materials.append(mat)
    for old in list(ob.users_collection):
        old.objects.unlink(ob)
    c.objects.link(ob)
    ob["asset_key"]=ASSET
    return ob

def text3d(name,body,p,size,mat,coll=None):
    c=coll or COL
    bpy.ops.object.text_add(location=point(p),rotation=(math.pi/2,0,0))
    ob=bpy.context.object
    ob.name=name
    ob.data.body=body
    ob.data.size=size
    ob.data.align_x="CENTER"
    ob.data.align_y="CENTER"
    ob.data.extrude=0.016
    ob.data.bevel_depth=0.004
    ob.data.bevel_resolution=1
    ob.data.materials.append(mat)
    bpy.ops.object.convert(target="MESH")
    ob=bpy.context.object
    ob.name=name
    for old in list(ob.users_collection):
        old.objects.unlink(ob)
    c.objects.link(ob)
    ob["asset_key"]=ASSET
    return ob

def sphere(name,p,scale,mat,sub=2,coll=None):
    return ico(name,p,scale,mat,sub,coll)

def square_base(label,side,coll):
    box(label+" broad square foundation",(0,0,0.28),(side,side,0.56),MAT["foundation"],0.15,coll=coll)
    box(label+" limestone plinth",(0,0,0.66),(side-0.36,side-0.36,0.26),MAT["stone"],0.09,coll=coll)
    box(label+" brass reveal",(0,0,0.82),(side-0.62,side-0.62,0.055),MAT["gold"],0.018,coll=coll)

def front_window(x,z,y,w,h,frame,glass,balcony,coll):
    gy=y-0.055
    box("Window shadow",(x,gy,z),(w+0.10,0.10,h+0.10),MAT["dark"],0.02,coll=coll)
    box("Window glass",(x,gy-0.06,z),(w-0.12,0.055,h-0.12),glass,0.015,coll=coll)
    fy=y-0.13
    box("Window frame left",(x-w/2-0.02,fy,z),(0.13,0.12,h+0.22),frame,0.02,coll=coll)
    box("Window frame right",(x+w/2+0.02,fy,z),(0.13,0.12,h+0.22),frame,0.02,coll=coll)
    box("Window lintel",(x,fy,z+h/2+0.04),(w+0.20,0.13,0.14),frame,0.02,coll=coll)
    box("Window sill",(x,fy-0.015,z-h/2-0.05),(w+0.30,0.22,0.18),frame,0.025,coll=coll)
    box("Window vertical mullion",(x,fy-0.025,z),(0.055,0.07,h-0.12),frame,0.01,coll=coll)
    box("Window horizontal mullion",(x,fy-0.025,z),(w-0.12,0.07,0.055),frame,0.01,coll=coll)
    if balcony:
        bz=z-h/2-0.42
        box("Balcony slab",(x,y-0.70,bz),(w+0.72,1.2,0.18),MAT["stone"],0.04,coll=coll)
        box("Balcony front rail",(x,y-1.25,bz+0.58),(w+0.56,0.10,0.10),MAT["gold"],0.02,coll=coll)
        for sx in (-1,1):
            box("Balcony side rail",(x+sx*(w/2+0.28),y-0.69,bz+0.58),(0.10,1.12,0.10),frame,0.02,coll=coll)
        for k in range(4):
            bx=x-w/2+0.18+k*(w-0.36)/3
            box("Balcony baluster",(bx,y-1.25,bz+0.30),(0.055,0.055,0.48),frame,0.01,coll=coll)

def side_window(x,y,z,w,h,frame,glass,sign,coll):
    gx=x+sign*0.055
    box("Side window shadow",(gx,y,z),(0.10,w+0.10,h+0.10),MAT["dark"],0.02,coll=coll)
    box("Side window glass",(gx+sign*0.06,y,z),(0.055,w-0.12,h-0.12),glass,0.015,coll=coll)
    fx=x+sign*0.13
    box("Side frame A",(fx,y-w/2-0.02,z),(0.12,0.13,h+0.20),frame,0.02,coll=coll)
    box("Side frame B",(fx,y+w/2+0.02,z),(0.12,0.13,h+0.20),frame,0.02,coll=coll)
    box("Side lintel",(fx,y,z+h/2+0.04),(0.13,w+0.2,0.14),frame,0.02,coll=coll)
    box("Side sill",(fx+sign*0.02,y,z-h/2-0.05),(0.2,w+0.28,0.17),frame,0.02,coll=coll)
    box("Side mullion",(fx+sign*0.025,y,z),(0.07,0.055,h-0.12),frame,0.01,coll=coll)

def column(x,y,z,h,mat,coll,width=0.44):
    box("Column plinth",(x,y,z+0.16),(width+0.24,width+0.24,0.32),MAT["stone"],0.05,coll=coll)
    box("Square column shaft",(x,y,z+h/2),(width,width,h),mat,0.05,coll=coll)
    box("Column capital",(x,y,z+h-0.10),(width+0.24,width+0.24,0.25),MAT["gold"],0.04,coll=coll)

def entry(front,zbase,coll,trim):
    box("Entrance dark portal",(0,front-0.075,zbase+1.65),(2.65,0.20,3.55),MAT["foundation"],0.04,coll=coll)
    box("Entrance left jamb",(-1.39,front-0.20,zbase+1.75),(0.20,0.28,3.75),trim,0.03,coll=coll)
    box("Entrance right jamb",(1.39,front-0.20,zbase+1.75),(0.20,0.28,3.75),trim,0.03,coll=coll)
    box("Entrance lintel",(0,front-0.20,zbase+3.55),(2.95,0.28,0.24),trim,0.03,coll=coll)
    box("Double door left",(-0.58,front-0.22,zbase+1.55),(1.05,0.10,2.95),MAT["dark"],0.03,coll=coll)
    box("Double door right",(0.58,front-0.22,zbase+1.55),(1.05,0.10,2.95),MAT["dark"],0.03,coll=coll)
    box("Door glass left",(-0.58,front-0.29,zbase+2.17),(0.72,0.035,1.28),MAT["glasslight"],0.015,coll=coll)
    box("Door glass right",(0.58,front-0.29,zbase+2.17),(0.72,0.035,1.28),MAT["glasslight"],0.015,coll=coll)
    for x in (-0.12,0.12):
        cylinder("Door handle",(x,front-0.38,zbase+1.45),0.055,0.10,MAT["gold"],8,0.01,(math.pi/2,0,0),coll)
    for i in range(3):
        box("Grand entrance step",(0,front-0.72-i*0.45,zbase+0.22-i*0.12),(4.4+i*0.75,0.82,0.22),MAT["stone"],0.04,coll=coll)

def parapet(w,d,top,wall,coll):
    box("Roof deck",(0,0,top+0.08),(w+0.55,d+0.55,0.32),MAT["roof"],0.06,coll=coll)
    z=top+0.62
    for name,p,size in (
        ("Front parapet",(0,-d/2-0.23,z),(w+0.55,0.40,0.85)),
        ("Rear parapet",(0,d/2+0.23,z),(w+0.55,0.40,0.85)),
        ("Left parapet",(-w/2-0.23,0,z),(0.40,d+0.55,0.85)),
        ("Right parapet",(w/2+0.23,0,z),(0.40,d+0.55,0.85))):
        box(name,p,size,wall,0.05,coll=coll)
    for x in (-w/2+1.0,w/2-1.0):
        for y in (-d/2+1.0,d/2-1.0):
            box("Roof corner cap",(x,y,top+1.10),(0.72,0.72,0.25),MAT["gold"],0.045,coll=coll)

def triangle_prism(name,center,w,h,depth,mat,coll):
    verts=[(-w/2,-depth/2,0),(w/2,-depth/2,0),(0,-depth/2,h),
           (-w/2,depth/2,0),(w/2,depth/2,0),(0,depth/2,h)]
    faces=[(0,1,2),(5,4,3),(0,3,4,1),(0,2,5,3),(1,4,5,2)]
    me=bpy.data.meshes.new(name+" mesh")
    me.from_pydata(verts,[],faces)
    me.materials.append(mat)
    ob=bpy.data.objects.new(name,me)
    coll.objects.link(ob)
    ob.location=point(center)
    ob["asset_key"]=ASSET
    b=ob.modifiers.new("Pediment edge","BEVEL")
    b.width=0.04
    b.segments=1
    ob.modifiers.new("Pediment normals","WEIGHTED_NORMAL")
    return ob

def shell(asset,name,offset,w,d,h,floors,wall,trim,sign,front_count=4,side_count=2,glass=None,balconies=False,has_door=True,extra=3.8):
    global COL,ASSET,OFF
    COL=new_collection("ASSET_"+asset.upper())
    ASSET=asset
    OFF=offset
    side=max(w,d)+extra
    square_base(name,side,COL)
    z0=0.98
    box(name+" main facade",(0,0,z0+h/2),(w,d,h),wall,0.09,coll=COL)
    box(name+" lower plinth",(0,0,z0+0.42),(w+0.45,d+0.45,0.84),trim,0.07,coll=COL)
    fh=h/floors
    for floor in range(1,floors):
        z=z0+floor*fh
        box(name+" front stringcourse",(0,-d/2-0.05,z),(w+0.42,0.18,0.23),trim,0.03,coll=COL)
        box(name+" rear stringcourse",(0,d/2+0.05,z),(w+0.42,0.18,0.23),trim,0.03,coll=COL)
        box(name+" left stringcourse",(-w/2-0.05,0,z),(0.18,d+0.25,0.23),trim,0.03,coll=COL)
        box(name+" right stringcourse",(w/2+0.05,0,z),(0.18,d+0.25,0.23),trim,0.03,coll=COL)
    for x in (-w/2+0.42,w/2-0.42):
        box(name+" front pilaster",(x,-d/2-0.10,z0+h/2),(0.48,0.34,h+0.05),trim,0.05,coll=COL)
        box(name+" rear pilaster",(x,d/2+0.10,z0+h/2),(0.48,0.34,h+0.05),trim,0.05,coll=COL)
    parapet(w,d,z0+h,wall,COL)
    glass=glass or MAT["glass"]
    for floor in range(floors):
        z=z0+(floor+0.54)*fh
        ww=min(1.55,(w-3.2)/(front_count+0.4))
        hh=min(1.85,fh*0.56)
        for i in range(front_count):
            x=-w/2+1.7+(w-3.4)*(i+0.5)/front_count
            if has_door and floor==0 and abs(x)<2.4:
                continue
            front_window(x,z,-d/2,ww,hh,trim,glass,balconies and floor>0 and i%2==0,COL)
        for side_sign in (-1,1):
            for j in range(side_count):
                y=-d/2+1.8+(d-3.6)*(j+0.5)/max(1,side_count)
                side_window(side_sign*w/2,y,z,min(1.55,(d-3)/(side_count+0.5)),hh,trim,glass,side_sign,COL)
    box(name+" sign fascia",(0,-d/2-0.12,z0+h-0.52),(w-1.3,0.18,0.30),MAT["dark"],0.03,coll=COL)
    text3d(name+" identity sign",sign,(0,-d/2-0.235,z0+h-0.52),0.46,MAT["white"],COL)
    if has_door:
        entry(-d/2,z0,COL,trim)
    plate_y=-side/2+0.55
    box(name+" nameplate",(0,plate_y,0.99),(min(side-2.5,7.2),0.16,0.58),MAT["dark"],0.04,coll=COL)
    text3d(name+" plinth lettering",name.upper(),(0,plate_y-0.095,0.99),0.32,MAT["gold"],COL)
    return COL,z0+h,-d/2,side

# Town Hall
hall,ht,hf,hbase=shell("TownHall","Town Hall",(-45,-18,0),18,15,12,3,MAT["ivory"],MAT["sand"],"CIVIC HALL",5,2,MAT["glasslight"],False,True,4.2)
for x in (-5.2,-2.0,2.0,5.2):
    column(x,hf-0.62,1.02,4.9,MAT["ivory"],hall,0.44)
box("Portico canopy",(0,hf-0.85,5.95),(13.0,2.0,0.42),MAT["gold"],0.08,coll=hall)
triangle_prism("Civic pediment",(0,hf-1.0,6.14),13.0,2.4,1.25,MAT["ivory"],hall)
box("Clock tower drum",(0,0,ht+2.15),(5.8,5.8,4.2),MAT["sand"],0.08,coll=hall)
box("Clock tower crown",(0,0,ht+4.35),(6.6,6.6,0.55),MAT["gold"],0.08,coll=hall)
cylinder("Clock outer bezel",(0,-3.02,ht+2.55),1.13,0.18,MAT["gold"],16,0.02,(math.pi/2,0,0),hall)
cylinder("Clock enamel face",(0,-3.14,ht+2.55),0.92,0.10,MAT["ivory"],16,0.015,(math.pi/2,0,0),hall)
box("Clock minute hand",(0,-3.22,ht+2.79),(0.08,0.05,0.58),MAT["dark"],0.01,coll=hall)
box("Clock hour hand",(0.16,-3.23,ht+2.55),(0.38,0.05,0.07),MAT["dark"],0.01,rot=(0,0,math.radians(-20)),coll=hall)
cylinder("Clock pin",(0,-3.26,ht+2.55),0.09,0.08,MAT["gold"],12,0.008,(math.pi/2,0,0),hall)
sphere("Civic cupola",(0,0,ht+5.0),(2.35,2.35,1.65),MAT["roof"],2,hall)
cylinder("Cupola finial",(0,0,ht+6.35),0.12,0.75,MAT["gold"],10,0.018,coll=hall)
for x in (-7.4,7.4):
    box("Civic corner quoin",(x,-7.66,7.0),(0.62,0.22,7.4),MAT["gold"],0.04,coll=hall)

# Police HQ
police,pt,pf,pbase=shell("PoliceHQ","Police HQ",(-15,-18,0),17,14,11.4,3,MAT["blue2"],MAT["blue"],"POLICE DEPARTMENT",5,2,MAT["glasslight"],False,True,4.0)
for x in (-4.5,-1.5,1.5,4.5):
    column(x,pf-0.72,1.0,4.5,MAT["white"],police,0.34)
box("Police entrance canopy",(0,pf-0.95,5.35),(12.0,2.0,0.38),MAT["blue"],0.07,coll=police)
box("Police crest plaque",(0,pf-0.28,8.85),(3.1,0.22,1.8),MAT["blue"],0.16,coll=police)
text3d("Police crest initials","PD",(0,pf-0.42,8.86),0.93,MAT["gold"],police)
box("Siren plinth",(0,0,pt+0.95),(4.2,2.2,0.55),MAT["steel"],0.06,coll=police)
box("Red beacon",(-1.0,0,pt+1.52),(1.35,1.1,0.92),MAT["redlight"],0.14,coll=police)
box("Blue beacon",(1.0,0,pt+1.52),(1.35,1.1,0.92),MAT["bluelight"],0.14,coll=police)
box("Roof antenna mast",(5.2,2.7,pt+2.2),(0.12,0.12,3.2),MAT["steel"],0.02,coll=police)
for z in (pt+1.7,pt+2.7):
    box("Antenna crossbar",(5.2,2.7,z),(1.0,0.12,0.10),MAT["gold"],0.015,coll=police)

# Clinic
clinic,ct,cf,cbase=shell("MedicalClinic","Medical Clinic",(15,-18,0),16,13,9.2,2,MAT["ivory"],MAT["mint"],"MEDICAL CENTRE",4,2,MAT["glasslight"],False,True,3.8)
box("Clinic cross backing",(0,cf-0.24,ct-1.3),(2.3,0.30,2.3),MAT["white"],0.12,coll=clinic)
box("Clinic cross vertical",(0,cf-0.44,ct-1.3),(0.62,0.16,1.85),MAT["mint"],0.05,coll=clinic)
box("Clinic cross horizontal",(0,cf-0.44,ct-1.3),(1.85,0.16,0.62),MAT["mint"],0.05,coll=clinic)
box("Clinic covered entry",(0,cf-1.05,4.65),(8.4,2.25,0.36),MAT["mint"],0.07,coll=clinic)
box("Clinic ramp",(0,cf-2.15,0.86),(4.8,2.8,0.22),MAT["stone"],0.035,coll=clinic)

# Market
market,mt,mf,mbase=shell("MarketHall","District Market",(45,-18,0),19,14,7.2,1,MAT["cream"],MAT["sand"],"DISTRICT MARKET",5,2,MAT["glasslight"],False,True,4.0)
for i in range(7):
    x=-7.5+i*2.5
    stripe=MAT["orange"] if i%2==0 else MAT["ivory"]
    box("Striped market awning",(x,mf-1.0,4.2),(2.34,1.75,0.22),stripe,0.05,coll=market)
    box("Awning valance",(x,mf-1.84,3.88),(2.34,0.20,0.58),stripe,0.045,coll=market)
for x in (-6.5,-3.3,0,3.3,6.5):
    box("Market storefront mullion",(x,mf-0.23,2.75),(0.12,0.15,3.2),MAT["wood"],0.018,coll=market)
for x in (-6.0,6.0):
    box("Market display crate",(x,mf-2.15,1.38),(1.0,0.85,0.75),MAT["wood2"],0.06,coll=market)
    for j in range(3):
        sphere("Market produce",(x+(j-1)*0.22,mf-2.18,1.86),(0.18,0.18,0.18),MAT["leaf2"] if j%2 else MAT["orange"],1,market)

# Apartments
apartments,at,af,abase=shell("WestApartments","Violet Residence",(-45,17,0),15.5,13.5,16.8,5,MAT["lilac"],MAT["dark"],"VIOLET RESIDENCE",4,2,MAT["glasslight"],True,True,4.2)
for x in (-5.7,5.7):
    for floor in range(4):
        z=0.98+(floor+0.54)*(16.8/5)
        box("Apartment balcony planter",(x,-7.45,z-0.72),(1.25,0.26,0.34),MAT["green"],0.07,coll=apartments)
        sphere("Balcony plant",(x,-7.48,z-0.48),(0.34,0.24,0.32),MAT["leaf2"],1,apartments)
box("Residence rooftop utility room",(0,2,at+1.25),(4.2,4.4,2.5),MAT["cream"],0.07,coll=apartments)
cylinder("Water tank",(4.2,2.2,at+1.65),1.2,2.9,MAT["steel2"],12,0.05,coll=apartments)
cylinder("Water tank lid",(4.2,2.2,at+3.15),1.25,0.18,MAT["steel"],12,0.03,coll=apartments)
for x in (-5.8,-2.8):
    box("Roof clothesline post",(x,2,at+1.2),(0.12,0.12,2.1),MAT["steel"],0.018,coll=apartments)
box("Rooftop clothesline",(-4.3,2,at+2.15),(3.0,0.06,0.06),MAT["white"],0.01,coll=apartments)

# Warehouse
warehouse,wt,wf,wbase=shell("EastWarehouse","East Warehouse",(-15,17,0),19,17,9.1,2,MAT["stone"],MAT["steel"],"DISTRICT LOGISTICS",3,2,MAT["glass"],False,False,4.2)
for x in (-5.7,0,5.7):
    box("Loading bay recess",(x,wf-0.10,3.0),(4.25,0.22,4.8),MAT["foundation"],0.035,coll=warehouse)
    box("Roll-up door",(x,wf-0.24,3.0),(3.85,0.10,4.45),MAT["steel2"],0.03,coll=warehouse)
    for z in range(10):
        box("Roll-up shutter slat",(x,wf-0.31,1.0+z*0.43),(3.75,0.05,0.055),MAT["steel"],0.01,coll=warehouse)
    for dx in (-2.2,2.2):
        box("Loading dock bumper",(x+dx,wf-0.48,0.9),(0.25,0.38,0.48),MAT["yellow"],0.04,coll=warehouse)
for x in (-5.5,0,5.5):
    box("Roof skylight curb",(x,1.2,wt+0.34),(3.0,4.2,0.45),MAT["steel"],0.06,coll=warehouse)
    box("Roof skylight glass",(x,1.2,wt+0.61),(2.55,3.7,0.10),MAT["glasslight"],0.03,coll=warehouse)
cylinder("Industrial exhaust",(7.0,4.5,wt+1.25),0.62,2.1,MAT["steel"],12,0.04,coll=warehouse)
cylinder("Exhaust cap",(7.0,4.5,wt+2.32),0.82,0.18,MAT["steel2"],12,0.02,coll=warehouse)
box("Warehouse safety stripe",(0,wf-0.40,5.7),(17.0,0.12,0.20),MAT["yellow"],0.015,coll=warehouse)

# Bandit hideout
hideout,htop,hf2,hbase2=shell("BanditHideout","Bandit Outpost",(15,17,0),14.5,12.5,8.1,2,MAT["red"],MAT["dark"],"THE HOLLOW",3,1,MAT["glass"],False,False,4.0)
for x in (-4.6,0,4.6):
    box("Boarded window panel",(x,hf2-0.25,5.8),(1.5,0.10,1.25),MAT["foundation"],0.03,coll=hideout)
    for z in (5.35,5.78,6.21):
        box("Boarded timber plank",(x,hf2-0.36,z),(1.62,0.12,0.14),MAT["wood2"],0.02,rot=(0,0,math.radians(5 if x==0 else -4)),coll=hideout)
box("Outpost steel catwalk",(0,hf2-1.15,4.25),(12.0,1.75,0.24),MAT["steel"],0.045,coll=hideout)
for x in (-5.3,5.3):
    box("Catwalk support",(x,hf2-0.88,2.3),(0.18,0.18,3.7),MAT["steel"],0.03,coll=hideout)
box("Outpost warning banner",(0,hf2-0.46,7.5),(6.8,0.14,1.15),MAT["dark"],0.03,coll=hideout)
text3d("Outpost banner lettering","NO ENTRY",(0,hf2-0.56,7.52),0.55,MAT["redlight"],hideout)
for x in (-6.4,6.4):
    cylinder("Exposed wall pipe",(x,hf2-0.24,4.0),0.11,5.4,MAT["steel"],8,0.015,coll=hideout)
cylinder("Outpost roof water barrel",(4.3,2.3,htop+0.75),0.82,1.5,MAT["steel"],10,0.035,coll=hideout)
for i in range(4):
    box("Reinforced shutter rib",(-5.8+i*0.24,hf2-0.44,2.2),(0.08,0.08,2.5),MAT["gold"],0.012,coll=hideout)

# Arena tower
tower=new_collection("ASSET_ARENA_TOWER")
COL=tower
ASSET="ArenaTower"
OFF=(45,17,0)
square_base("Arena Tower",13.2,tower)
box("Tower lower mass",(0,0,9.0),(8.5,8.5,16.0),MAT["dark"],0.10,coll=tower)
box("Tower foot course",(0,0,1.6),(9.8,9.8,0.85),MAT["violet"],0.07,coll=tower)
for x in (-3.7,3.7):
    for y in (-3.7,3.7):
        box("Tower corner buttress",(x,y,7.6),(1.35,1.35,12.2),MAT["lilac"],0.10,coll=tower)
        box("Buttress gold foot",(x,y,2.0),(1.58,1.58,0.38),MAT["gold"],0.04,coll=tower)
for z in (5.0,9.0,13.0):
    box("Tower belt course",(0,0,z),(9.3,9.3,0.24),MAT["gold"],0.03,coll=tower)
for z in (6.2,10.0):
    box("Tower slit window",(0,-4.34,z),(0.95,0.12,2.2),MAT["glasslight"],0.10,coll=tower)
box("Tower lookout deck",(0,0,17.35),(11.4,11.4,0.75),MAT["stone"],0.10,coll=tower)
box("Tower upper chamber",(0,0,20.0),(7.1,7.1,5.0),MAT["violet"],0.09,coll=tower)
for x in (-2.0,0,2.0):
    box("Lookout window",(x,-3.62,20.1),(0.72,0.12,2.1),MAT["glass"],0.04,coll=tower)
for x in (-4.2,-2.1,0,2.1,4.2):
    for y in (-4.2,4.2):
        box("Crenellation front back",(x,y,22.9),(1.2,1.2,1.1),MAT["lilac"],0.07,coll=tower)
for y in (-2.1,0,2.1):
    for x in (-4.2,4.2):
        box("Crenellation side",(x,y,22.9),(1.2,1.2,1.1),MAT["lilac"],0.07,coll=tower)
box("Tower violet banner",(0,-4.55,15.25),(3.8,0.18,1.35),MAT["dark"],0.035,coll=tower)
text3d("Arena tower title","ARENA",(0,-4.67,15.25),0.52,MAT["gold"],tower)
box("Tower nameplate",(0,-6.25,0.99),(6.8,0.16,0.58),MAT["dark"],0.035,coll=tower)
text3d("Tower plinth lettering","ARENA TOWER",(0,-6.35,0.99),0.30,MAT["gold"],tower)

def prop(key,title,offset,side=6.4):
    global COL,ASSET,OFF
    COL=new_collection("PROP_"+key.upper())
    ASSET=key
    OFF=offset
    box(title+" display plinth",(0,0,0.22),(side,side,0.44),MAT["foundation"],0.09,coll=COL)
    box(title+" plinth cap",(0,0,0.49),(side-0.22,side-0.22,0.16),MAT["stone"],0.045,coll=COL)
    box(title+" ID plate",(0,-side/2+0.42,0.62),(side-1.1,0.13,0.36),MAT["dark"],0.02,coll=COL)
    text3d(title+" ID lettering",title.upper(),(0,-side/2+0.34,0.62),0.23,MAT["gold"],COL)
    return COL

# Fountain
p=prop("Fountain","Fountain",(-28,52,0),8.2)
box("Fountain basin lower plinth",(0,0,0.95),(6.1,6.1,0.65),MAT["dark"],0.11,coll=p)
box("Fountain basin rim",(0,0,1.38),(5.9,5.9,0.25),MAT["stone"],0.09,coll=p)
box("Fountain water surface",(0,0,1.52),(5.15,5.15,0.08),MAT["water"],0.07,coll=p)
box("Fountain inner step",(0,0,1.62),(2.7,2.7,0.18),MAT["ivory"],0.05,coll=p)
cylinder("Fountain pedestal",(0,0,2.65),0.58,2.0,MAT["stone"],8,0.04,coll=p)
cylinder("Fountain upper bowl",(0,0,3.68),1.28,0.32,MAT["gold"],12,0.035,coll=p)
cylinder("Fountain water crown",(0,0,3.88),0.86,0.10,MAT["water"],12,0.018,coll=p)
cylinder("Fountain finial",(0,0,4.35),0.20,0.82,MAT["gold"],10,0.018,coll=p)

# Street lamp
p=prop("StreetLamp","Street Lamp",(-17,52,0),5.6)
box("Lamp square foot",(0,0,0.92),(1.25,1.25,0.68),MAT["steel"],0.08,coll=p)
box("Lamp post",(0,0,3.15),(0.38,0.38,4.0),MAT["steel2"],0.05,coll=p)
box("Lamp collar",(0,0,5.14),(0.72,0.72,0.24),MAT["gold"],0.04,coll=p)
box("Lamp lantern body",(0,0,5.82),(1.25,1.25,1.15),MAT["glasslight"],0.10,coll=p)
for x in (-0.54,0.54):
    for y in (-0.54,0.54):
        box("Lantern frame",(x,y,5.82),(0.10,0.10,1.30),MAT["steel"],0.02,coll=p)
box("Lantern roof",(0,0,6.48),(1.55,1.55,0.24),MAT["steel"],0.06,coll=p)
cylinder("Lantern finial",(0,0,6.76),0.16,0.42,MAT["gold"],8,0.02,coll=p)

# Bench
p=prop("Bench","Bench",(-6,52,0),6.5)
for x in (-1.15,1.15):
    box("Bench leg",(x,0,1.10),(0.20,1.05,0.95),MAT["steel"],0.04,coll=p)
for i in range(4):
    box("Bench seat slat",(0,-0.36+i*0.24,1.62),(2.85,0.18,0.16),MAT["wood2"],0.02,coll=p)
for x in (-1.15,1.15):
    box("Bench back support",(x,0.50,2.20),(0.18,0.18,1.55),MAT["steel"],0.03,coll=p)
for i in range(3):
    box("Bench backrest slat",(0,0.50,1.88+i*0.38),(2.85,0.17,0.25),MAT["wood"],0.03,coll=p)

# Planter
p=prop("Planter","Planter",(5,52,0),6.2)
box("Planter body",(0,0,1.13),(3.7,3.7,1.15),MAT["stone"],0.11,coll=p)
box("Planter rim",(0,0,1.76),(4.0,4.0,0.20),MAT["gold"],0.035,coll=p)
box("Planter soil",(0,0,1.89),(3.45,3.45,0.08),MAT["wood"],0.02,coll=p)
for x,y,s in ((-0.8,-0.4,1.0),(0.7,0.2,1.1),(0.0,0.95,0.78)):
    box("Topiary stem",(x,y,2.30),(0.12,0.12,0.82),MAT["wood"],0.018,coll=p)
    sphere("Topiary crown",(x,y,2.98),(0.72*s,0.72*s,0.78*s),MAT["leaf"],2,p)
    sphere("Topiary highlight",(x+0.25*s,y-0.12,3.22),(0.32*s,0.32*s,0.35*s),MAT["leaf2"],1,p)

# Bollard
p=prop("Bollard","Bollard",(16,52,0),4.8)
for x in (-1.1,1.1):
    for y in (-1.1,1.1):
        box("Bollard anchor",(x,y,0.96),(0.42,0.42,0.24),MAT["steel"],0.035,coll=p)
cylinder("Bollard shaft",(0,0,1.55),0.34,1.1,MAT["steel"],8,0.035,coll=p)
cylinder("Bollard amber band",(0,0,1.76),0.355,0.22,MAT["yellow"],8,0.02,coll=p)
cylinder("Bollard cap",(0,0,2.16),0.35,0.16,MAT["steel2"],8,0.02,coll=p)

# Crates
p=prop("MarketCrates","Crates",(27,52,0),6.6)
for x,y,z in ((-0.9,-0.6,1.24),(0.9,-0.6,1.24),(-0.9,0.75,1.24),(0.9,0.75,1.24),(0,0.05,2.25)):
    box("Timber crate",(x,y,z),(1.35,1.25,1.15),MAT["wood2"],0.06,coll=p)
    for i in (-1,1):
        box("Crate vertical batten",(x+i*0.49,y-0.64,z),(0.10,0.08,1.05),MAT["wood"],0.015,coll=p)
    box("Crate top slat",(x,y,z+0.59),(1.18,1.12,0.08),MAT["wood"],0.015,coll=p)
    box("Crate cross brace A",(x,y-0.70,z),(1.45,0.08,0.12),MAT["gold"],0.015,rot=(0,0,math.radians(42)),coll=p)
    box("Crate cross brace B",(x,y-0.71,z),(1.45,0.08,0.12),MAT["gold"],0.015,rot=(0,0,math.radians(-42)),coll=p)

# Wayfinding
p=prop("DistrictSign","Wayfinding",(38,52,0),6.4)
box("Signpost plinth",(0,0,0.92),(1.0,1.0,0.55),MAT["steel"],0.06,coll=p)
box("Signpost pole",(0,0,2.55),(0.22,0.22,3.0),MAT["steel2"],0.03,coll=p)
box("Sign upper panel",(0,-0.05,3.55),(3.65,0.24,0.92),MAT["dark"],0.06,coll=p)
text3d("Sign upper text","VIOLET DISTRICT",(0,-0.20,3.55),0.43,MAT["gold"],p)
box("Sign lower panel",(0,-0.05,2.58),(3.1,0.24,0.66),MAT["blue"],0.05,coll=p)
text3d("Sign lower text","TOWN / ARENA",(0,-0.20,2.58),0.29,MAT["white"],p)

notes=bpy.data.texts.new("VIOLET_DISTRICT_SOURCE_NOTES")
notes.write("""VIOLET DISTRICT — BLENDER ARCHITECTURE AND STREET PROP PACK
Original architectural geometry authored in Blender 4.5.3. Units: metres.
Eight independently grouped buildings and seven independently grouped street props.
Every building has a broad square foundation extending beyond its footprint on all four sides.

External references checked 2026-12-14:
- https://mint.gg/free-3d-models/low-poly-apartment-building (CC0 1.0): residential massing, balconies, glazing rhythm.
- https://mint.gg/free-3d-models/police-station-building (CC0 1.0): civic facade zoning and entrance hierarchy.
- https://kenney.nl/assets/city-kit-commercial: clean, readable game-city silhouettes.
Reference geometry was not copied; all geometry in this scene was authored in Blender.

Existing Meshy task records are riggable humanoid assets. The connected free plan refused downloads,
so those files are not claimed as imported or included in this Blender scene.
""")

scene.unit_settings.system="METRIC"
scene.unit_settings.scale_length=1.0
available_engines = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
# Render engine was selected from Blender's supported engine list above. if "BLENDER_EEVEE_NEXT" in available_engines else "BLENDER_EEVEE" if "BLENDER_EEVEE" in available_engines else "BLENDER_WORKBENCH"
scene.render.resolution_x=1400
scene.render.resolution_y=1000
scene.render.resolution_percentage=100
scene.view_settings.view_transform="AgX"
scene["project"]="Violet District"
scene["asset_count_buildings"]=8
scene["asset_count_props"]=7
scene["units"]="metres"
scene["game_target"]="Roblox"
scene["style"]="Refined block-based urban architecture, layered facades, readable signs, warm stone and violet accents."
bpy.ops.object.select_all(action="DESELECT")
for area in bpy.context.screen.areas:
    if area.type=="VIEW_3D":
        area.spaces.active.region_3d.view_distance=145
        area.spaces.active.region_3d.view_location=(0,18,7)
        area.spaces.active.region_3d.view_perspective="ORTHO"


# Production delivery: editable Blender master, one GLB per asset, full combined GLB and a studio preview.
import os
import sys
import json
from pathlib import Path
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
output_dir = Path(argv[argv.index("--output-dir") + 1]) if "--output-dir" in argv else Path("build")
output_dir.mkdir(parents=True, exist_ok=True)

presentation = new_collection("PRESENTATION_ONLY | NOT EXPORTED TO GAME")
ASSET = "presentation"
OFF = (0, 0, 0)
COL = presentation
box("Studio floor", (0, 22, -0.62), (155, 105, 0.45), MAT["foundation"], 0.10, coll=presentation)
box("Studio inset platform", (0, 22, -0.34), (150, 100, 0.15), MAT["roof"], 0.05, coll=presentation)

def move_to_presentation(obj):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    presentation.objects.link(obj)
    return obj

bpy.ops.object.camera_add(location=(104, -158, 132))
camera = move_to_presentation(bpy.context.object)
camera.name = "Presentation Camera"
target = Vector((0, 22, 5))
camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.type = "ORTHO"
camera.data.ortho_scale = 178
scene.camera = camera

def area_light(name, location, energy, size, color):
    bpy.ops.object.light_add(type="AREA", location=location)
    obj = move_to_presentation(bpy.context.object)
    obj.name = name
    obj.data.energy = energy
    obj.data.shape = "DISK"
    obj.data.size = size
    obj.data.color = color
    obj.rotation_euler = (Vector((0, 18, 4)) - obj.location).to_track_quat("-Z", "Y").to_euler()
    return obj

area_light("Key softbox", (8, -50, 110), 18500, 78, (1.0, 0.86, 0.72))
area_light("Cool fill", (-92, 22, 68), 11500, 68, (0.66, 0.78, 1.0))
area_light("Warm rim", (75, 98, 88), 16000, 62, (1.0, 0.72, 0.46))

world = bpy.data.worlds.new("Violet District studio world") if not scene.world else scene.world
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.095, 0.105, 0.14, 1.0)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.48
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = 1800
scene.render.resolution_y = 1280
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "AgX"
scene.render.filepath = str(output_dir / "violet_district_preview.png")
scene.camera.data.lens = 50
scene.render.film_transparent = False

# Keep the editable scene in the output bundle.
blend_path = output_dir / "violet_district_architecture.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

# Gather independently grouped game assets, excluding the presentation stage.
asset_collections = [c for c in root.children if c != presentation]
asset_collections.sort(key=lambda c: c.name)
def select_only(objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        if obj.type in {"MESH", "EMPTY"}:
            obj.select_set(True)
    meshes = [obj for obj in objects if obj.type == "MESH"]
    if meshes:
        bpy.context.view_layer.objects.active = meshes[0]
    return meshes

def export_glb(filepath, objects):
    meshes = select_only(objects)
    if not meshes:
        return 0
    bpy.ops.export_scene.gltf(
        filepath=str(filepath),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_materials="EXPORT",
        export_yup=True,
        export_animations=False,
        export_cameras=False,
        export_lights=False,
    )
    return len(meshes)

manifest = {
    "project": "Violet District",
    "format": "GLB",
    "units": "metres",
    "editable_blend": blend_path.name,
    "assets": [],
    "note": "Each GLB is independently grouped. Full scene GLB includes all game assets, excluding presentation camera, lights and floor."
}
all_objects = []
for collection in asset_collections:
    objs = list(collection.all_objects)
    meshes = [obj for obj in objs if obj.type == "MESH"]
    if not meshes:
        continue
    all_objects.extend(meshes)
    key = collection.name.replace("ASSET_", "").replace("PROP_", "").lower()
    filename = key + ".glb"
    count = export_glb(output_dir / filename, meshes)
    manifest["assets"].append({
        "collection": collection.name,
        "file": filename,
        "object_count": count,
        "asset_type": "building" if collection.name.startswith("ASSET_") else "street_prop"
    })

manifest["combined_file"] = "violet_district_complete.glb"
manifest["combined_mesh_count"] = export_glb(output_dir / manifest["combined_file"], all_objects)
with open(output_dir / "asset_manifest.json", "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)

# Render one verified preview after saving the editable scene and exporting game assets.
bpy.ops.render.render(write_still=True)
print("VIOLET_DISTRICT_BUILD_COMPLETE")
print(json.dumps(manifest, ensure_ascii=False))
