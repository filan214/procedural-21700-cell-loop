"""Run in the delivered .blend to compare the evaluated datablocks to the tracking export."""
import json
import sys
from pathlib import Path
import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from cell import PARTS,probe,state

s=bpy.context.scene
objects={o['id']:o for o in s.objects if o.type=='MESH'}
assert set(objects)=={p.id for p in PARTS}
assert (s.frame_start,s.frame_end,s.render.fps)==(0,287,30)
assert (s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage)==(1080,1920,100)
assert s.view_settings.view_transform=='Khronos PBR Neutral' and s.view_settings.exposure==-1
assert s.render.image_settings.color_mode=='RGBA' and s.render.image_settings.color_depth=='16'
for o in objects.values():
    assert all(k in o for k in ('xv','grp','seed','tbase','hamp','st','probe_vertex'))
    assert all(any(n.type=='GROUP' and n.node_tree.name=='Strobe' for n in m.material.node_tree.nodes)
               for m in o.material_slots)
mesh_total=sum(len(o.data.vertices) for o in objects.values())
dg=bpy.context.evaluated_depsgraph_get()
max_delta=0.
for f in range(288):
    s.frame_set(f)
    assert s.cycles.samples==(512 if f<12 else 128)
    for p in PARTS:
        o=objects[p.id].evaluated_get(dg)
        max_delta=max(max_delta,abs(o['temperature_C']-probe(p,f)))
        assert int(o['st'])==state(p,f)
assert max_delta<.001
out=dict(mesh_count=len(objects),vertices=mesh_total,frames=288,temperature_error_C=max_delta,
         shared_strobe=True,checked_id_property_states=288*len(objects),image_settings='PNG 16-bit RGBA',
         artist_scene=bpy.data.filepath)
(ROOT/'board/scene-verification.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
