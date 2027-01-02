"""Sample the intermediate rig and write the partial action for the IK pass."""
import math
from collections import defaultdict

import numpy as np
from mathutils import Quaternion

from .profile import CENTER, CHEST, DATA, FIELDS, SIDES, SPINE


def local(m, p, matrix=None):
    return m.convert_space(pose_bone=p, matrix=p.matrix if matrix is None else matrix,
                           from_space='POSE', to_space='LOCAL')


def relative(parent, child):
    return parent.bone.matrix_local.to_quaternion().inverted() @ child.bone.matrix_local.to_quaternion()


def lift(f, name):
    p = f.pose.bones[name]
    return (f.matrix_world.to_3x3() @ (p.head - p.bone.head_local)).z


def center_curve(down, loop):
    pad = 'wrap' if loop else 'edge'
    window = np.hanning(13)
    peak = np.lib.stride_tricks.sliding_window_view(np.pad(down, 3, mode=pad), 7).max(1)
    return np.convolve(np.pad(peak, 6, mode=pad), window / window.sum(), 'valid')


def sample(scene, rig):
    m, f, sampled, knees = rig
    bones = m.pose.bones
    start = scene.frame_start
    count = scene.frame_end - start + 1
    loop = m["C_Ciclo"]
    base = m["C_Base"]
    m.animation_data.action = None
    for c in sampled:
        c.mute = False
    for c in knees:
        c.mute = True
    for name, field in FIELDS.items():
        if field == 'location':
            bones[name].location = (0, base if name == CENTER else 0, 0)
        else:
            bones[name].rotation_quaternion = (1, 0, 0, 0)

    tracks = defaultdict(list)
    weights = defaultdict(list)
    down = []

    def put(name, value):
        rows = tracks[name]
        if isinstance(value, Quaternion) and rows and value.dot(rows[-1]) < 0:
            value.negate()
        rows.append(value)

    for t in range(start, start + count):
        scene.frame_set(t)
        need = 0
        for side in SIDES:
            thigh, knee, ankle = bones[side.thigh], bones[side.knee], bones[side.ankle]
            foot, toe = bones[side.foot_ik], bones[side.toe_ik]
            v = thigh.head - foot.head
            reach = ((thigh.bone.head_local - knee.bone.head_local).length
                     + (knee.bone.head_local - ankle.bone.head_local).length - .0014 / m.scale.x)
            need = max(need, v.z - math.sqrt(max(0, reach*reach - v.x*v.x - v.y*v.y)))
            put(side.thigh, local(m, thigh).to_quaternion())

            # Keep the planted target and blend toward rest foot length as the foot rises.
            delta = toe.head - foot.head
            length = DATA['foot_lengths'][side.ankle]
            rise = max(lift(f, side.foot_f), lift(f, side.ball_f))
            u = min(1., max(0., (rise - .006) / .014))
            alpha = u*u*(3 - 2*u)
            weights[side.thigh].append(alpha)
            mat = toe.matrix.copy()
            mat.translation = toe.head.lerp(foot.head + delta.normalized()*length, alpha*m["C_Puntas"])
            put(side.toe_ik, local(m, toe, mat).translation)

            arm = bones[side.arm]
            q = local(m, arm).to_quaternion()
            angle = q.to_swing_twist('Y')[1]
            gain = min(1., (math.pi - abs(angle)) / .65)
            twist = Quaternion((0,1,0), angle * m["C_Brazos"] * gain)
            rel = relative(arm, bones[side.twist])
            put(side.arm, q @ twist.inverted())
            put(side.twist, rel.inverted() @ twist @ rel)
        down.append(need)
        chest = local(m, bones[CHEST]).to_quaternion()
        rel = relative(bones[SPINE], bones[CHEST])
        put(SPINE, local(m, bones[SPINE]).to_quaternion() @ rel
            @ Quaternion().slerp(chest, m["C_Columna"]) @ rel.inverted())

    tracks[CENTER] = [(0, base + y, 0) for y in center_curve(down, loop)]
    # Filter the original pre-IK samples without feeding corrections back.
    for name, alpha in weights.items():
        source = tracks.pop(name)
        for t, q in enumerate(source):
            correction = 0
            for d, w in ((-2,1), (-1,4), (1,4), (2,1)):
                other = source[(t+d) % count if loop else min(count-1, max(0, t+d))]
                correction += (q.inverted() @ other).to_swing_twist('Y')[1] * w / 16
            delta = max(-.09, min(.09, correction)) * m["C_Rodillas"] * alpha[t]
            put(name, q @ Quaternion((0,1,0), delta))
    for c in knees:
        c.mute = False
    for c in sampled:
        c.mute = True
    return tracks


def write_action(scene, m, action, tracks):
    action["C_generated"] = True
    m.animation_data.action = action
    slot = action.slots.new('OBJECT', m.name)
    m.animation_data.action_slot = slot
    bag = action.layers.new('C').strips.new(type='KEYFRAME').channelbags.new(slot)
    for name, rows in tracks.items():
        if m["C_Ciclo"]:
            last = rows[0].copy() if isinstance(rows[0], Quaternion) else rows[0]
            if isinstance(last, Quaternion) and last.dot(rows[-1]) < 0:
                last.negate()
            rows.append(last)
        data = np.asarray(rows)
        if not np.isfinite(data).all():
            raise ValueError(f"{name} · check the source for non-finite values")
        for axis, col in enumerate(data.T):
            fc = bag.fcurves.new(m.pose.bones[name].path_from_id(FIELDS[name]), index=axis)
            fc.keyframe_points.add(len(col))
            keys = np.column_stack((np.arange(len(col)) + scene.frame_start, col))
            fc.keyframe_points.foreach_set('co', keys.astype('f').ravel())
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
            fc.update()
            if m["C_Ciclo"]:
                fc.modifiers.new('CYCLES')
