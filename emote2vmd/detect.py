"""Identify the active motion and resolve the requested frame range."""
import math
from typing import NamedTuple

import numpy as np

from .profile import DATA, check

NO_EMOTE = "Send an emote to this character from FortnitePorting"
REQUIRED = {'pelvis', 'spine_01', 'foot_l', 'foot_r'}
SEAM = ('pelvis','spine_01','thigh_l','thigh_r','calf_l','calf_r','foot_l','foot_r')
MAX_AUTO = 12000


class Input(NamedTuple):
    action: object
    slot: object
    strips: tuple
    label: str


class Span(NamedTuple):
    start: int
    end: int
    loop: bool


def curves(action, slot):
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                if bag.slot_handle == slot.handle:
                    for c in bag.fcurves:
                        if not c.mute and not (c.group and c.group.mute) and (c.keyframe_points or c.sampled_points):
                            yield c


def bone_name(fc):
    return fc.data_path.split('"')[1] if fc.data_path.startswith('pose.bones["') else ''


def bounds(action, slot):
    check(action and slot and slot.id_data == action and slot.target_id_type == 'OBJECT',
          "Assign the character's slot in the Action Editor")
    start, end = math.inf, -math.inf
    found = set()
    for fc in curves(action,slot):
        name = bone_name(fc)
        if name not in DATA['source']:
            check(fc.data_path not in ('location','scale','rotation_euler','rotation_quaternion'),
                  "Use an FK emote without object transforms")
            continue
        check(fc.is_valid and fc.data_path.rsplit('.',1)[-1] in ('location','rotation_quaternion','scale'),
              f"{action.name} · unsupported curve on {name}")
        found.add(name)
        a,b = fc.range()
        start,end = min(a,start),max(b,end)
    missing = REQUIRED - found
    check(not missing, f"{action.name} · missing channels for {', '.join(sorted(missing))}. {NO_EMOTE}")
    if action.use_frame_range:
        start,end = action.frame_range
    return math.floor(start), math.ceil(end)


def tracks(ad):
    solo = any(t.is_solo for t in ad.nla_tracks)
    for t in ad.nla_tracks:
        if not (t.is_solo if solo else not t.mute):
            continue
        for s in t.strips:
            if s.mute or (s.use_animated_influence and s.influence == 0 and not s.fcurves):
                continue
            yield s


def identify(f):
    ad = f.animation_data
    check(ad, NO_EMOTE)
    check(not ad.use_tweak_mode and not ad.drivers, "Exit NLA Tweak Mode and use FK without drivers")
    action = ad.action if ad.action_influence > 0 else None
    slot = ad.action_slot if action else None
    strips = tuple(sorted(tracks(ad),key=lambda s:s.frame_start)) if ad.use_nla else ()
    check(action or strips, NO_EMOTE)
    check(not (action and strips), "Both an action and NLA strips are active. Choose a single source")
    if action:
        bounds(action,slot)
    for s in strips:
        check(s.type=='CLIP', "Use simple NLA action strips")
        bounds(s.action,s.action_slot)
    label = action.name if action else strips[0].action.name
    return Input(action,slot,strips,label)


def seam(strip):
    """Look for a loop seam within one period of a repeated action."""
    a,b = strip.action_frame_start,strip.action_frame_end
    check(2 <= b-a <= MAX_AUTO, "Unsupported strip duration. Choose a manual range")
    # Compare local pelvis and leg poses. Both signs of q represent the same rotation.
    paths = {(bone_name(c), c.data_path.rsplit('.',1)[-1], c.array_index):c
             for c in curves(strip.action,strip.action_slot) if bone_name(c) in SEAM}
    times = np.arange(a,b+1.,dtype=float)
    times[-1] = b
    error = np.zeros(len(times))
    used = 0
    for n in SEAM:
        for field,size in (('location',3),('rotation_quaternion',4)):
            group = [paths.get((n,field,i)) for i in range(size)]
            if not all(group):
                continue
            x = np.array([[fc.evaluate(float(t)) for t in times] for fc in group]).T
            if size == 4:
                x /= np.maximum(1.e-9,np.linalg.norm(x,axis=1,keepdims=True))
                error += np.minimum(((x-x[-1])**2).sum(1),((x+x[-1])**2).sum(1))
                used += 1
            else:
                error += ((x-x[-1])**2).sum(1)
    check(used >= 3 and error.max() > 1.e-7, "Insufficient leg motion. Choose a manual range")
    hits = np.flatnonzero(error[:-2] < .01**2)
    if not len(hits):
        return None
    chosen = int(np.argmin(error[:-2]))
    check(not any(abs(int(i)-chosen)>2 and error[i] <= max(1e-10,4*error[chosen]) for i in hits),
          "Multiple possible loop points. Choose a manual range")
    return float(times[chosen])


def simple(s):
    return (not s.use_animated_time and not s.use_reverse and not s.use_animated_influence
            and not s.use_auto_blend and not s.blend_in and not s.blend_out
            and s.blend_type=='REPLACE' and s.scale>0)


def timeline(strip,t):
    return strip.frame_start + (t-strip.action_frame_start)*strip.scale


def loop_span(strips, intro):
    last = strips[-1]
    check(len(strips)<=2 and all(simple(s) for s in strips)
          and all(s.repeat==1 for s in strips[:-1]),
          "Complex blending or repeats. Choose a manual range")
    if len(strips)==2:
        first = strips[0]
        check(first.frame_end <= last.frame_start <= first.frame_end+1.001,
              "Strips overlap or have gaps. Choose a manual range")
    match = seam(last)
    begin = last.action_frame_start if match is None else match
    start,limit = timeline(last,begin),timeline(last,last.action_frame_end)
    # Prefer an identical take in the first strip to avoid sampling across
    # a strip boundary or rounding a large repeat index.
    if len(strips)==2:
        first = strips[0]
        if (first.action_frame_start <= begin and first.action_frame_end == last.action_frame_end
                and first.scale == last.scale and match is not None and seam(first)==match
                and same_take(first,last,begin)):
            start,limit = timeline(first,begin),first.frame_end
        elif match is not None and begin > last.action_frame_start:
            check(not intro, "Duplicate intro. Choose a manual range")
    if intro:
        start = strips[0].frame_start
    check(abs(start-round(start))<.001 and abs(limit-round(limit))<.001,
          "Fractional period. Choose a manual range")
    return Span(round(start),round(limit)-1,not intro)


def same_take(first,last,start):
    def samples(s):
        times = np.linspace(start,s.action_frame_end,7)
        return {(fc.data_path,fc.array_index):tuple(fc.evaluate(float(t)) for t in times)
                for fc in curves(s.action,s.action_slot) if bone_name(fc) in DATA['source']}
    return samples(first)==samples(last)


def full_span(entry):
    """Include the final key and skip redundant NLA repeats in the editable range."""
    if entry.action:
        return Span(*bounds(entry.action,entry.slot),False)
    strips = entry.strips
    first = strips[0]
    limit = first.frame_start
    for i,strip in enumerate(strips):
        if strip.repeat <= 1:
            limit = max(limit,strip.frame_end)
            continue
        # FortnitePorting may place the entire take first and then repeat
        # the whole take or just a section of it.
        if (i == 1 and first.repeat == 1 and first.scale == strip.scale
                and first.action_frame_start <= strip.action_frame_start
                and first.action_frame_end == strip.action_frame_end
                and simple(first) and simple(strip)
                and same_take(first,strip,strip.action_frame_start)):
            continue
        # The end of a repeat belongs to the next iteration.
        limit = max(limit, math.ceil(timeline(strip,strip.action_frame_end))-1)
    return Span(max(0,math.floor(first.frame_start)), math.ceil(limit), False)


def interval(entry, settings):
    strips = entry.strips
    if settings.range_mode == 'MANUAL':
        span = Span(settings.start,settings.end,False)
    elif entry.action:
        check(not strips, "Choose a manual range for this blend")
        check(settings.range_mode=='AUTO', "Intro + Loop requires a repeating NLA strip")
        span = Span(*bounds(entry.action,entry.slot),False)
    elif strips[-1].repeat>1:
        span = loop_span(strips,settings.range_mode=='INTRO')
    else:
        check(settings.range_mode=='AUTO', "No repeated loop detected")
        check(len(strips)==1 and simple(strips[0]), "Multiple strips or blending. Choose a manual range")
        span = Span(math.floor(strips[0].frame_start),math.ceil(strips[0].frame_end),False)
    start,end,loop = span
    check(0 <= start < end <= 1048574, "Select at least two frames starting at frame 0 or later")
    ranges = [(x.frame_start,x.frame_end) for x in strips]
    if entry.action:
        ranges.append(bounds(entry.action,entry.slot))
    check(any(a<=end and start<=b for a,b in ranges)
          and start>=math.floor(min(a for a,b in ranges)) and end<=math.ceil(max(b for a,b in ranges)),
          "Choose a range within the animation")
    for s in strips:
        period = (s.action_frame_end-s.action_frame_start)*s.scale
        if s.repeat>2:
            check(min(end,s.frame_end)-max(start,s.frame_start) <= 2*period,
                  "Limit the range to one or two periods of the strip")
    return span
