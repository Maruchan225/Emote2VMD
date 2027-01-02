"""Drive the calibrated MMD rig directly from a private copy of the live FK input."""
from contextlib import ExitStack
from math import isfinite
from pathlib import Path

import bpy
from mathutils import Matrix

from . import detect, rig, solver, vmd
from .profile import DATA, OPTIONS, check


def selected(context):
    obj = context.view_layer.objects.active
    check(obj and obj.type == 'ARMATURE' and obj.select_get(), "Select the character armature")
    check(sum(o.type == 'ARMATURE' for o in context.selected_objects) == 1,
          "Select only one armature")
    check(obj.mode in {'OBJECT', 'POSE'}, "Switch to Object or Pose Mode")
    return obj


def validate_source(obj):
    """Check the FK contract. Only Bone data supplies rest geometry."""
    check(not obj.parent and not obj.constraints and obj.data.pose_position == 'POSE',
          "Use an unparented FK rig in Pose Position without object constraints")
    check(all(abs(x - y) < 2e-6 for a, b in zip(obj.matrix_world, Matrix.Identity(4))
              for x, y in zip(a, b)), "Restore the original object transform (origin, zero rotation, unit scale)")
    for name, parent in DATA["source"].items():
        bone = obj.data.bones.get(name)
        check(bone is not None, f"Missing {name}. Import with Default Rig (FK) and Merge Armatures")
        check((bone.parent.name if bone.parent else None) == parent,
              f"{name} · unexpected hierarchy, expected parent {parent}")
        pose = obj.pose.bones[name]
        check(pose.rotation_mode == 'QUATERNION' and not pose.constraints
              and bone.use_inherit_rotation and bone.use_local_location and not bone.use_connect
              and not bone.use_relative_parent and bone.inherit_scale == 'FULL',
              f"{name} · use the original FK rig without extra constraints")
        check(bone.length > 1e-6 and all(isfinite(x) for row in bone.matrix_local for x in row)
              and all(map(isfinite, bone.tail_local)), f"{name} · invalid rest geometry")


def inspect(context):
    obj = selected(context)
    entry = detect.identify(obj)
    span = detect.interval(entry, context.scene.emote2vmd)
    validate_source(obj)
    fps = context.scene.render.fps / context.scene.render.fps_base
    check(abs(fps - 30) <= .001, "Set the scene frame rate to 30 FPS (base 1)")
    return obj, entry, span


def retain(scene, intermediate, source, original):
    """Reconnect live FK constraints before discarding the temporary copy."""
    for bone in intermediate.pose.bones:
        for constraint in bone.constraints:
            if getattr(constraint, "target", None) == source:
                constraint.target = original
    scene.collection.objects.link(intermediate)
    intermediate.select_set(False, view_layer=bpy.context.view_layer)


def convert(context, path, *, keep=False):
    original, entry, span = inspect(context)
    scene = context.scene
    # Remove each new datablock in reverse creation order, including on failure.
    with ExitStack() as scratch, ExitStack() as output:
        with vmd.destination(Path(path)) as fp:
            temp = bpy.data.scenes.new("VMD · Evaluation")
            scratch.callback(bpy.data.scenes.remove, temp, do_unlink=True)
            temp.render.fps = 30
            temp.frame_start, temp.frame_end = span.start, span.end
            layer = temp.view_layers[0]

            # Copy the live rest data and object with its action/NLA binding.
            # Scrubbing this scene leaves the user's playhead and pose untouched.
            source_data = original.data.copy()
            scratch.callback(bpy.data.armatures.remove, source_data, do_unlink=True)
            source = original.copy()
            scratch.callback(bpy.data.objects.remove, source, do_unlink=True)
            source.data = source_data
            source.name = "VMD · FK source"
            source.hide_viewport = False
            temp.collection.objects.link(source)
            source.select_set(False, view_layer=layer)

            armature = bpy.data.armatures.new("VMD · Intermediate")
            output.callback(bpy.data.armatures.remove, armature, do_unlink=True)
            intermediate = bpy.data.objects.new("VMD · Intermediate", armature)
            output.callback(bpy.data.objects.remove, intermediate, do_unlink=True)
            temp.collection.objects.link(intermediate)
            with context.temp_override(scene=temp, view_layer=layer):
                temp.frame_set(span.start)
                # Edit Mode operators may otherwise resolve the original window's object.
                with context.temp_override(active_object=intermediate, object=intermediate,
                                           selected_objects=[intermediate],
                                           selected_editable_objects=[intermediate]):
                    mapping = rig.build(context, intermediate, source, span.loop, OPTIONS)
                tracks = solver.sample(temp, mapping)
                action = bpy.data.actions.new("VMD · " + entry.label)
                output.callback(bpy.data.actions.remove, action, do_unlink=True)
                solver.write_action(temp, intermediate, action, tracks)
                vmd.write(fp, temp, intermediate)
            if keep:
                retain(scene, intermediate, source, original)
        # Keep the rig only once the VMD has been committed successfully.
        if keep:
            output.pop_all()
    return span
