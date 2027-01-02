"""Build the intermediate rig and verify its rest matrices and constraints."""
import bpy

from .profile import DATA, Rig, CENTER, OFFSETS, check


def make_bones(context, m):
    context.view_layer.objects.active = m
    m.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    try:
        for name, row in DATA['target'].items():
            b = m.data.edit_bones.new(name)
            b.head, b.tail, b.roll = row['edit_head'], row['edit_tail'], row['roll']
            if row['parent']:
                b.parent = m.data.edit_bones[row['parent']]
            for key in ('use_connect','inherit_scale','use_inherit_rotation','use_local_location',
                        'use_relative_parent','use_deform'):
                setattr(b, key, row[key])
    finally:
        bpy.ops.object.mode_set(mode='OBJECT')
    errors = {}
    for name, row in DATA['target'].items():
        b = m.data.bones[name]
        b.hide = name.startswith(('_dummy_', '_shadow_'))
        values = [v for r in b.matrix_local for v in r] + list(b.tail_local)
        expected = row['matrix'] + row['tail']
        if values != expected:
            errors[name] = max(abs(x-y) for x,y in zip(values,expected))
    if errors:
        raise ValueError(f"Rest pose mismatch on {len(errors)} bones {list(errors.items())[:5]}, maximum error {max(errors.values())}")


def build(context, m, f, loop, options):
    m.scale = (DATA['scale'],)*3
    m["EMOTE2VMD_intermediate"] = True
    make_bones(context, m)
    m.animation_data_create()
    m.pose.ik_solver = DATA['solver']
    m['C_Base'] = OFFSETS[CENTER][1]
    m['C_Ciclo'] = loop
    for key,value in options.items():
        m['C_'+key] = value
    rig = Rig(m,f,[],[])
    for name, row in DATA['target'].items():
        p = m.pose.bones[name]
        for key,value in DATA['poses'][row['pose']].items():
            setattr(p,key,value)
        if name in OFFSETS:
            p.location = OFFSETS[name]
        for order,(num,role,sub,state) in enumerate(DATA['stacks'].get(name,())):
            spec = DATA['profiles'][num]
            c = p.constraints.new(spec['type'])
            c.name = DATA['names'][name][order]
            if role in ('M','F'):
                c.target = f if role == 'F' else m
                c.subtarget = sub
            for key,value in spec.items():
                if key != 'type':
                    setattr(c,key,value)
            c.mute = state == 'Mute'
            if state == 'Muestra':
                rig.sampled.append(c)
            if state == 'Resolver':
                rig.knees.append(c)
    context.view_layer.update()
    for name,stack in DATA['stacks'].items():
        for c,(num,role,sub,state) in zip(m.pose.bones[name].constraints,stack,strict=True):
            check(c.is_valid, f"{name} · invalid constraint {c.name}")
            for key,value in DATA['profiles'][num].items():
                check(getattr(c,key)==value, f"{name} / {c.name} · check {key}")
    return rig
