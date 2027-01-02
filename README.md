# Emote2VMD

Export Fortnite emotes from Blender to MikuMikuDance as `.vmd` files.

## Install

Drag `Emote2VMD-v0.1.0.zip` into Blender and enable **Emote2VMD**.

## Requirements

- Blender 5.1.1 or 5.3.0
- Fortnite
- FortnitePorting

## FortnitePorting settings

| Setting | Value |
| --- | --- |
| Rig | Default Rig (FK) |
| Merge Armatures | On |
| Reorient Bones | On |
| Import Sockets | Off |
| Import Virtual Bones | Off |
| Bone Length | 4.00 |

## Export an emote

1. Set Blender to **30 FPS**.
2. Export the skin to Blender first, then export the emote.
3. Select the armature and open **Emote2VMD**.
4. Click **Convert to VMD** and choose a filename.

The retargeting was calibrated for **Nobara Kugisaki** (`F_MED_RoosterMelt`), the only officially supported skin. Other medium female skins may work, but results can vary.

---

By **Maruchan225** · Code licensed under [GPL-3.0-or-later](LICENSE)

Thanks to **Tda**, creator of Tda Hatsune Miku Append (Ver. 1.10), and **Narupajin** for permission to use the [modified skeletal data](THIRD_PARTY_NOTICES.md). Thanks also to the Blender and FortnitePorting contributors.
