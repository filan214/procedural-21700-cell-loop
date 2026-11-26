"""Build, track, save or render the cylindrical-cell film in Blender 5.2.

blender -b --factory-startup -P scripts/scene.py -- --track --track2d --save
blender -b --factory-startup -P scripts/scene.py -- --frames 0-287
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from camera import HEIGHT, SENSOR_MM, WIDTH, WINDINGS, Shot, core_lock, fold, opacity, placed, pose, section_open
from cell import ACTS, PARTS, act, compression, probe, ptc, sim_seconds, state, value
from shaders import materials


def options():
    p = argparse.ArgumentParser()
    p.add_argument('--track', action='store_true')
    p.add_argument('--track2d', action='store_true')
    p.add_argument('--save', action='store_true')
    p.add_argument('--frames')
    p.add_argument('--size', type=int, default=100)
    p.add_argument('--quality', choices=['preview','final'], default='final')
    p.add_argument('--lookdev', action='store_true')
    p.add_argument('--output', type=Path)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not (1 <= args.size <= 100 or args.size == 200):
        p.error('--size must be 1 through 100, or 200 for native 4K')
    return args


def frame_numbers(text):
    result = []
    for token in text.split(','):
        a, delim, b = token.strip().partition('-')
        start, stop = int(a), int(b) if delim else int(a)
        if not 0 <= start <= stop <= 287:
            raise ValueError('Frames must increase within 0 through 287')
        result.extend(range(start,stop+1))
    return list(dict.fromkeys(result))


def configure(s,args):
    s.name = '21700 | Optical and thermal inspection'
    s.frame_start, s.frame_end, s.render.fps = 0,287,30
    s.unit_settings.system='METRIC'
    s.unit_settings.length_unit='MILLIMETERS'
    s.render.engine='CYCLES'
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX'
    devices=[d for d in pref.get_devices_for_type('OPTIX') if d.type=='OPTIX']
    if not devices:
        raise RuntimeError('The OptiX GPU selected in the preflight is unavailable')
    for d in pref.devices:
        d.use=(d.type=='OPTIX' and d.id==devices[0].id)
    s.cycles.device='GPU'
    s.cycles.samples=128
    s.cycles.use_adaptive_sampling=True
    s.cycles.adaptive_threshold=.03
    s.cycles.use_denoising=True
    s.cycles.denoiser='OPTIX'
    s.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL'
    s.cycles.seed=21700
    s.cycles.use_animated_seed=False
    s.cycles.max_bounces=8
    s.cycles.diffuse_bounces=2
    s.cycles.glossy_bounces=3
    s.cycles.transmission_bounces=6
    s.cycles.transparent_max_bounces=32
    s.cycles.sample_clamp_indirect=3.
    s.cycles.film_transparent_glass=False
    s.render.use_motion_blur=True
    s.render.motion_blur_shutter=.5
    s.render.motion_blur_position='CENTER'
    factor=2 if args.size==200 else 1
    s.render.resolution_x, s.render.resolution_y=WIDTH*factor, HEIGHT*factor
    s.render.resolution_percentage=min(args.size,100)
    s.render.film_transparent=True
    s.render.use_persistent_data=True
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGBA'
    s.render.image_settings.color_depth='16'
    s.render.image_settings.compression=20
    s.view_settings.view_transform='Khronos PBR Neutral'
    s.view_settings.exposure=-1.
    s.render.filepath='//../renders/raw/'
    for f, name in ACTS:
        s.timeline_markers.new(name.title(),frame=f)
    s['model']='Generic 21700 / dimensions and measured references in board/OBJECT.md'
    s['thermal_scale']='T = 25 + 70 v^1.6 degrees C'
    s['seed']=21700
    for window in bpy.data.screens:
        for area in window.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
                area.spaces.active.clip_start=.0001


def collection(scene,name):
    c=bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


def lighting(scene, target):
    world=scene.world or bpy.data.worlds.new('Studio')
    world.name='Neutral reflection room'
    scene.world=world
    world.use_nodes=True
    nt=world.node_tree
    nt.nodes.clear()
    path=nt.nodes.new('ShaderNodeLightPath')
    base=nt.nodes.new('ShaderNodeBackground')
    base.inputs['Color'].default_value=(.72,.80,.91,1.)
    base.inputs['Strength'].default_value=.28
    glass=nt.nodes.new('ShaderNodeBackground')
    glass.inputs['Color'].default_value=(.97,.98,1.,1.)
    glass.inputs['Strength'].default_value=1.65
    mix=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(path.outputs['Is Transmission Ray'],mix.inputs[0])
    nt.links.new(base.outputs[0],mix.inputs[1])
    nt.links.new(glass.outputs[0],mix.inputs[2])
    output=nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(mix.outputs[0],output.inputs['Surface'])
    for n,loc in [(path,(-580,240)),(base,(-290,120)),(glass,(-290,-60)),(mix,(0,100)),(output,(230,100))]:
        n.location=loc
    lights = [
        ('Key / long white strip',(-.095,-.085,.07),.029,.29,1.35,(.93,.96,1.0)),
        ('Edge / silver strip',(.100,.039,.065),.013,.28,2.15,(.75,.86,1.)),
        ('Crown / overhead card',(.019,-.040,.175),.092,.062,1.95,(1.,.95,.88)),
    ]
    for name,xyz,w,h,power,col in lights:
        lamp=bpy.data.lights.new(name,'AREA')
        lamp.shape='RECTANGLE'
        lamp.size,lamp.size_y,lamp.energy,lamp.color=w,h,power,col
        obj=bpy.data.objects.new(name,lamp)
        target.objects.link(obj)
        obj.location=xyz
        obj.rotation_euler=(-Vector(xyz)).to_track_quat('-Z','Y').to_euler()


def object_table(s):
    finishes=materials()
    groups={k:collection(s,k.title()) for k in ('shell','core','small')}
    objects,vertices={},{}
    for p in PARTS:
        path=ROOT/'renders'/'cache'/f'{p.id}.npz'
        with np.load(path,allow_pickle=False) as cache:
            verts=np.array(cache['verts'],dtype=np.float32)
            faces=np.asarray(cache['faces'],dtype=np.int32)
            mat=np.asarray(cache['mat'],dtype=np.int32)
        if faces.ndim!=2 or faces.shape[1] not in (3,4) or len(mat)!=len(faces):
            raise ValueError(f'{path.name}: expected triangle or quad face rows and one material id per row')
        indices=faces[faces>=0]
        counts=(faces>=0).sum(axis=1,dtype=np.int32)
        if counts.min()<3 or indices.min()<0 or indices.max()>=len(verts):
            raise ValueError(f'{path.name}: invalid face')
        me=bpy.data.meshes.new(p.name)
        me.vertices.add(len(verts))
        me.vertices.foreach_set('co',(verts*.001).ravel())
        me.loops.add(len(indices))
        me.loops.foreach_set('vertex_index',indices.ravel())
        me.polygons.add(len(faces))
        me.polygons.foreach_set('loop_start',np.cumsum(counts,dtype=np.int32)-counts)
        me.update(calc_edges=True)
        mats=['Graphite','NMC','Copper','Aluminium','Separator'] if p.id in WINDINGS else [p.material,'Polished','Recess']
        for m in mats:
            me.materials.append(finishes[m])
        me.polygons.foreach_set('material_index',mat)
        me.polygons.foreach_set('use_smooth',np.ones(len(mat),dtype=bool))
        me.set_sharp_from_angle(angle=math.radians(34))
        obj=bpy.data.objects.new(p.id+'  '+p.name,me)
        groups[p.grp].objects.link(obj)
        for key,v in vars(p).items():
            obj[key]=list(v) if isinstance(v,tuple) else v
        obj['loc0']=[0.,0.,p.z]
        obj['temperature_C']=25.
        obj['st']=float(state(p,0))
        obj['v']=0.
        obj['opacity']=1.
        obj['section']=0.
        obj['noise_time']=0.
        radial=np.hypot(verts[:,0],verts[:,1])
        # The probe is a specific surface vertex on the positive shoulder,
        # selected on the camera-facing edge of the highest ring/foil.
        top=np.flatnonzero(verts[:,2]>=verts[:,2].max()-.000002)
        facing=(.42*verts[top,0]-.91*verts[top,1])/np.maximum(radial[top],.001)
        nearest=int(top[np.argmax(facing)])
        obj['probe_vertex']=nearest
        obj['probe_local_mm']=verts[nearest].tolist()
        obj['probe_radius_m']=float(radial[nearest])*.001
        obj['probe_z_m']=float(verts[nearest,2])*.001
        obj['radial_inv_m']=1000./max(float(np.ptp(radial)),.7)
        obj['axial_inv_m']=1000./max(float(np.ptp(verts[:,2])),1.2)
        num=int(p.id[1:])
        # A deeper optical section at each outer turn exposes the hotter core.
        edge = -.45 if num==5 else (.40 + (num-6)*.105 if p.id in WINDINGS else .80)
        obj['section_edge']=edge
        objects[p.id]=obj
        vertices[p.id]=verts
    return objects,vertices


class Curves:
    def __init__(self,owner):
        a=bpy.data.actions.new(owner.name+' | shot clock')
        slot=a.slots.new(owner.id_type,owner.name)
        anim=owner.animation_data_create()
        anim.action,anim.action_slot=a,slot
        strip=a.layers.new('Film').strips.new(type='KEYFRAME')
        self.bag=strip.channelbag(slot,ensure=True)

    def add(self,path,times,values,index=0,hold=False):
        fc=self.bag.fcurves.new(path,index=index)
        vals=np.column_stack([times,values]).astype(np.float32)
        fc.keyframe_points.add(len(vals))
        fc.keyframe_points.foreach_set('co',vals.ravel())
        mode='CONSTANT' if hold else 'LINEAR'
        # enum values from RNA rather than relying on Blender's numeric encoding
        enum=bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items[mode].value
        fc.keyframe_points.foreach_set('interpolation',np.full(len(vals),enum,dtype=np.int32))
        fc.update()
        return fc


def camera_settings(cam,view):
    # Rows are the positive axes of the camera in world space.
    rotation=Matrix(view.axes.T).to_quaternion()
    data=cam.data
    cam.location=view.eye*.001
    cam.rotation_quaternion=rotation
    data.lens=view.lens_mm
    data.shift_x=(WIDTH/2-view.centre[0])/HEIGHT
    data.shift_y=(view.centre[1]-HEIGHT/2)/HEIGHT
    data.dof.focus_distance=view.focus*.001


def bake(scene,cam,shot,objects,args):
    ints=np.arange(288,dtype=float)
    # Within a boundary frame the shutter samples the outgoing or incoming
    # pose of that same act. Its neighbouring act never enters the exposure.
    bounds={frame for frame,_ in ACTS}
    ends={frame-1 for frame,_ in ACTS}|{287}
    times,clocks=[],[]
    for n in range(288):
        for offset in (-.25,0,.25):
            times.append(n+offset)
            clocks.append(float(n) if (offset<0 and n in bounds) or (offset>0 and n in ends) else n+offset)
    print('Baking the camera from measured vertex projections',flush=True)
    cameras=[shot.view(f) for f in clocks]
    camera_curves=Curves(cam)
    for i,col in enumerate(np.array([v.eye*.001 for v in cameras]).T):
        camera_curves.add('location',times,col,index=i)
    rotation=np.array([tuple(Matrix(v.axes.T).to_quaternion()) for v in cameras])
    for i,col in enumerate(rotation.T):
        camera_curves.add('rotation_quaternion',times,col,index=i)
    data_curves=Curves(cam.data)
    data_curves.add('lens',times,[v.lens_mm for v in cameras])
    data_curves.add('shift_x',times,[(WIDTH/2-v.centre[0])/HEIGHT for v in cameras])
    data_curves.add('shift_y',times,[(v.centre[1]-HEIGHT/2)/HEIGHT for v in cameras])
    data_curves.add('dof.focus_distance',times,[v.focus*.001 for v in cameras])
    props={}
    for p in PARTS:
        curves=Curves(objects[p.id])
        xyz=np.array([pose(p,f)*.001 for f in clocks])
        for i,col in enumerate(xyz.T):
            curves.add('location',times,col,index=i)
        if p.id in ('P13','P14','P23','P24','P25','P26'):
            curves.add('rotation_euler',times,[fold(p,f) for f in clocks],index=1)
        therm=[probe(p,f) for f in ints]
        props[p.id]=[
            curves.add('["st"]',ints,[state(p,f) for f in ints],hold=True),
            curves.add('["v"]',ints,[value(t) for t in therm]),
            curves.add('["temperature_C"]',ints,therm),
            curves.add('["opacity"]',ints,[opacity(p,f) for f in ints]),
            curves.add('["section"]',ints,[section_open(f) for f in ints]),
            curves.add('["noise_time"]',ints,ints*.006),
            curves.add('hide_render',ints,[opacity(p,f)<=0 for f in ints],hold=True),
        ]
    c=Curves(scene)
    samples=[512,128] if args.quality=='final' else [20,12]
    thresholds=[.01,.03] if args.quality=='final' else [.12,.15]
    c.add('cycles.samples',[0,12],samples,hold=True)
    c.add('cycles.adaptive_threshold',[0,12],thresholds,hold=True)
    return props


def tracks(shot, track3, track2):
    series,screen=[],[]
    angles=np.linspace(0,2*math.pi,32,endpoint=False)
    directions=np.stack((np.cos(angles),np.sin(angles)),axis=0)
    for f in range(288):
        v=shot.view(f)
        seat=v.project(np.array([[0.,0.,31.4]]))[0][0]
        row={'frame':f,'parts':{},'seat':seat.round(3).tolist()}
        rec={'frame':f,'act':act(f),'sim_seconds':sim_seconds(f),'compression':compression(f),
             'ptc':ptc(f),'cid':'INTACT','vent':'INTACT','parts':{}}
        hot=max(PARTS,key=lambda p:probe(p,f))
        rec.update(hottest=hot.id,max_C=round(probe(hot,f),4))
        for p in PARTS:
            pos=pose(p,f)
            temp=probe(p,f)
            st=state(p,f)
            val=value(temp)
            rec['parts'][p.id]={'centre_mm':pos.round(6).tolist(),'temperature_C':round(temp,5),
                                'v':round(val,7),'st':st}
            if track2:
                points,z=v.project(placed(shot.samples[p.id],p,f))
                lo,hi=points.min(axis=0),points.max(axis=0)
                corners=points[np.argmax(points@directions,axis=0)].round(2).tolist()
                hull=[]
                for c in corners:
                    if c not in hull: hull.append(c)
                visible=bool(opacity(p,f)>.001 and np.all(hi >= 0) and np.all(lo <= [WIDTH,HEIGHT]))
                row['parts'][p.id]={'box':np.r_[lo,hi].round(3).tolist(),'hull':hull,
                    'depth':round(float(z.mean()),5),'visible':visible,'st':st,'v':round(val,7),
                    'centre':((hi+lo)*.5).round(3).tolist(),'seat':v.project(pos[None,:])[0][0].round(3).tolist()}
        series.append(rec)
        screen.append(row)
    for enabled,name,rows in [(track3,'track',series),(track2,'track2d',screen)]:
        if enabled:
            dest=ROOT/'board'/(name+'.json')
            dest.write_text(json.dumps(rows,separators=(',',':')),encoding='utf-8')
            print('Wrote',dest,flush=True)


def render(s,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    s.render.filepath=str(path.resolve())
    started=time.perf_counter()
    bpy.ops.render.render(write_still=True)
    record=dict(file=path.resolve().relative_to(ROOT).as_posix(),seconds=round(time.perf_counter()-started,3),
                frame=s.frame_current,samples=s.cycles.samples,threshold=s.cycles.adaptive_threshold,
                width=s.render.resolution_x*s.render.resolution_percentage//100,
                height=s.render.resolution_y*s.render.resolution_percentage//100,device=s.cycles.device)
    with (ROOT/'board/render-times.jsonl').open('a',encoding='utf-8') as log:
        log.write(json.dumps(record)+'\n')
    print('Rendered',path,flush=True)


def lookdev(s,cam,shot,objects,props,args):
    for curves in props.values():
        for fc in curves:
            fc.mute=True
    cam.animation_data.action=None
    cam.data.animation_data.action=None
    s.render.resolution_x,s.render.resolution_y=WIDTH,HEIGHT
    s.render.resolution_percentage=50
    s.render.use_motion_blur=False
    folder=args.output or ROOT/'renders'/'lookdev'
    for pose_name,f in [('assembled',0),('exploded',89),('core',110),('cap',89)]:
        s.frame_set(f)
        camera_settings(cam,shot.view(f,'cap' if pose_name=='cap' else None))
        for i,mode in enumerate(('solid','glass','field')):
            for p in PARTS:
                obj=objects[p.id]
                obj['st']=float(i)
                obj['v']=value(probe(p,240)) if i==2 else 0.
                obj['section']=1. if pose_name=='assembled' and i==2 else 0.
                obj['opacity']=opacity(p,f) if pose_name=='core' else 1.
                if pose_name=='cap' and p.id not in ('P02','P04','P15','P16','P17','P18','P19','P20'):
                    obj['opacity']=0.
                obj.hide_render=obj['opacity']<=0
                obj.update_tag(refresh={'OBJECT','DATA'})
            bpy.context.view_layer.update()
            render(s,folder/f'{pose_name}_{mode}.png')


def main():
    args=options()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    configure(scene,args)
    targets=collection(scene,'Photography')
    lighting(scene,targets)
    lens=bpy.data.cameras.new('Portrait gate')
    cam=bpy.data.objects.new('Inspection camera',lens)
    targets.objects.link(cam)
    cam.rotation_mode='QUATERNION'
    lens.sensor_fit='VERTICAL'
    lens.sensor_height=SENSOR_MM
    lens.clip_start=.00015
    lens.clip_end=3.
    lens.dof.use_dof=True
    lens.dof.aperture_fstop=1.4
    lens.dof.aperture_blades=7
    scene.camera=cam
    objects,vertices=object_table(scene)
    shot=Shot(vertices)
    del vertices
    props=bake(scene,cam,shot,objects,args)
    scene.frame_set(0)
    if args.track or args.track2d:
        tracks(shot,args.track,args.track2d)
    if args.save:
        dest=ROOT/'deliver'/'21700.blend'
        dest.parent.mkdir(exist_ok=True)
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True)
    if args.lookdev:
        lookdev(scene,cam,shot,objects,props,args)
    if args.frames:
        if args.lookdev:
            raise ValueError('Run --lookdev and --frames as separate Blender invocations')
        folder=args.output or ROOT/'renders'/'raw'
        for f in frame_numbers(args.frames):
            scene.frame_set(f)
            render(scene,folder/f'{f:04d}.png')
    print('Scene finished.',flush=True)


if __name__=='__main__':
    main()
