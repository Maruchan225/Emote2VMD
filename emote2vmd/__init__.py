# SPDX-FileCopyrightText: 2026 Maruchan225
# SPDX-License-Identifier: GPL-3.0-or-later

bl_info = {
    "name": "Emote2VMD",
    "author": "Maruchan225",
    "version": (0, 1, 0),
    "blender": (5, 1, 1),
    "location": "3D Viewport > Sidebar > Emote2VMD",
    "description": "Export the selected Fortnite FK armature's current motion to MMD bone animation (VMD)",
    "warning": "Only F_MED_RoosterMelt is supported. Other FK rigs are unverified.",
    "category": "Animation",
}

import bpy

from .ui import CLASSES, EMOTE2VMD_PG_settings


def register():
    done = []
    try:
        for cls in CLASSES:
            bpy.utils.register_class(cls)
            done.append(cls)
        bpy.types.Scene.emote2vmd = bpy.props.PointerProperty(type=EMOTE2VMD_PG_settings)
    except Exception:
        for cls in reversed(done):
            bpy.utils.unregister_class(cls)
        raise


def unregister():
    del bpy.types.Scene.emote2vmd
    for cls in reversed(CLASSES):
        if cls.is_registered:
            bpy.utils.unregister_class(cls)
