"""Viewport panel and VMD export operator."""
import hashlib
import os
import re
import textwrap

import bpy
from bpy_extras.io_utils import ExportHelper

from . import convert, detect
from .profile import check

# Keep the panel in English even when Blender has translations for common labels.
UI_CONTEXT = "Emote2VMD"


def binding(f):
    ad = f.animation_data
    def key(a):
        return (a.session_uid,a.name,tuple(a.frame_range)) if a else None
    state = [f.session_uid]
    if ad:
        state.extend((key(ad.action),ad.action_slot_handle,ad.use_nla,ad.action_blend_type,ad.action_influence))
        for t in ad.nla_tracks:
            state.append((t.name,t.mute,t.is_solo))
            for s in t.strips:
                state.append((s.name,s.mute,key(s.action),s.action_slot_handle,s.frame_start,s.frame_end,
                              s.action_frame_start,s.action_frame_end,s.repeat,s.scale,s.blend_type))
    return hashlib.sha256(repr(state).encode()).hexdigest()


def current_skin():
    layer = bpy.context.view_layer
    obj = layer.objects.active if layer else None
    return obj if obj and obj.type == 'ARMATURE' else None


def value(cfg, key):
    f = current_skin()
    if f and key in cfg and cfg.get("interval_source") == binding(f):
        return cfg[key]
    if key == "interval_mode" or not f:
        return 0
    try:
        span = detect.full_span(detect.identify(f))
    except ValueError:
        return 0
    return span.start if key == "interval_start" else span.end


def store(cfg, key, number):
    f = current_skin()
    if not f:
        return
    token = binding(f)
    if cfg.get("interval_source") != token:
        for field in ("interval_start","interval_end","interval_mode"):
            if field in cfg:
                del cfg[field]
        cfg["interval_source"] = token
    cfg[key] = number


class EMOTE2VMD_PG_settings(bpy.types.PropertyGroup):
    # Read range defaults without modifying the scene or registering handlers.
    range_mode: bpy.props.EnumProperty(name="Range", translation_context=UI_CONTEXT, items=[
        ('MANUAL','Manual','Export a full take or a custom range, including both endpoints',0),
        ('AUTO','Auto','Use the detected range and close a repeated NLA loop',1),
        ('INTRO','Intro + Loop','Include the intro and one loop without an extra closing key',2)],
        get=lambda self: value(self,"interval_mode"),
        set=lambda self,v: store(self,"interval_mode",v))
    start: bpy.props.IntProperty(name="Start", translation_context=UI_CONTEXT, min=0,
        get=lambda self: value(self,"interval_start"),
        set=lambda self,v: store(self,"interval_start",v))
    end: bpy.props.IntProperty(name="End", translation_context=UI_CONTEXT, min=0,
        get=lambda self: value(self,"interval_end"),
        set=lambda self,v: store(self,"interval_end",v))
    keep: bpy.props.BoolProperty(
        name="Keep intermediate rig", translation_context=UI_CONTEXT, default=False,
        description="Keep a new rig linked to this character after each export")


class EMOTE2VMD_OT_convert(bpy.types.Operator,ExportHelper):
    bl_idname = "emote2vmd.convert"
    bl_label = "Convert to VMD"
    bl_translation_context = UI_CONTEXT
    bl_description = "Retarget the current animation and save a new VMD file"
    filename_ext = ".vmd"
    filter_glob: bpy.props.StringProperty(default="*.vmd",options={'HIDDEN'})
    check_existing: bpy.props.BoolProperty(default=False,options={'HIDDEN'})
    expected: bpy.props.StringProperty(options={'HIDDEN','SKIP_SAVE'})

    def invoke(self,context,event):
        try:
            f, entry, _ = convert.inspect(context)
            self.expected = binding(f)
            name = re.sub(r'[^\w .-]', '_',entry.label).strip(' .')
            self.filepath = os.path.join(bpy.path.abspath("//"),(name or 'emote') + ".vmd")
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        return ExportHelper.invoke(self,context,event)

    def execute(self,context):
        try:
            if self.expected:
                check(self.expected == binding(convert.selected(context)),
                      "The animation source changed. Reopen the export dialog")
            keep = context.scene.emote2vmd.keep
            span = convert.convert(context,bpy.path.abspath(self.filepath), keep=keep)
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}
        self.report({'INFO'},f"Saved VMD · {span.start}–{span.end} · {self.filepath}")
        return {'FINISHED'}


def notice(layout,message):
    for line in textwrap.wrap(message,34):
        layout.label(text=line, translate=False)


class VIEW3D_PT_emote2vmd_convert(bpy.types.Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Emote2VMD"
    bl_label = "Emote2VMD"
    bl_translation_context = UI_CONTEXT

    def draw(self,context):
        scene = context.scene
        cfg = scene.emote2vmd
        layout = self.layout
        fps = scene.render.fps/scene.render.fps_base
        ok = False
        try:
            f = convert.selected(context)
            layout.label(text=f.name,icon='ARMATURE_DATA', translate=False)
            entry = detect.identify(f)
            layout.label(text=entry.label,icon='ACTION', translate=False)
            layout.prop(cfg,'range_mode')
            if cfg.range_mode == 'MANUAL':
                row = layout.row(align=True)
                row.prop(cfg,'start')
                row.prop(cfg,'end')
            span = detect.interval(entry,cfg)
            if cfg.range_mode != 'MANUAL':
                layout.label(text=f"{span.start}–{span.end} · " + ("Loop" if span.loop else "No closing key"), translate=False)
            layout.label(text=f"{span.end-span.start+1} frames · {fps:g} FPS",icon='TIME', translate=False)
            convert.validate_source(f)
            check(abs(fps-30)<=.001, "Set the scene frame rate to 30 FPS (base 1)")
            ok = True
        except ValueError as exc:
            notice(layout,str(exc))
        layout.prop(cfg,"keep")
        main = layout.row()
        main.enabled = ok
        main.scale_y = 1.5
        main.operator("emote2vmd.convert",icon='EXPORT')


CLASSES = (EMOTE2VMD_PG_settings,EMOTE2VMD_OT_convert,VIEW3D_PT_emote2vmd_convert)
