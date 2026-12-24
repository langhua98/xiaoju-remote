import bpy, numpy as np
from mathutils import Vector
def setup(res=(600,860),samples=6):
    sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=samples; sc.cycles.use_denoising=False
    w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.35,.36,.4,1)
    s=bpy.data.lights.new('s','SUN'); s.energy=3; so=bpy.data.objects.new('s',s); so.rotation_euler=(0.9,-0.3,-0.5); sc.collection.objects.link(so)
    sc.view_settings.view_transform='Standard'; sc.render.resolution_x,sc.render.resolution_y=res
def shot(path,az,tgt,scale,el=0.0,d=3):
    a=np.radians(az); e=np.radians(el); t=Vector(tgt)
    loc=t+Vector((np.sin(a)*np.cos(e)*d,-np.cos(a)*np.cos(e)*d,np.sin(e)*d))
    c=bpy.data.cameras.new('c'); c.type='ORTHO'; c.ortho_scale=scale; o=bpy.data.objects.new('c',c); bpy.context.scene.collection.objects.link(o)
    o.location=loc; o.rotation_euler=(t-loc).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.camera=o
    bpy.context.scene.render.filepath=path; bpy.ops.render.render(write_still=True)
