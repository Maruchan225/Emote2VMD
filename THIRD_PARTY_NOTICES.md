# Third-party notices

## Tda Hatsune Miku Append (Ver. 1.10)

**Tda** created the original model. **Narupajin** reviewed the intended use and granted permission to use and distribute the modified skeletal data as part of Emote2VMD, a free Blender add-on with open-source code.

The file `emote2vmd/profile_d.json` contains modified skeletal data derived from this model. Emote2VMD uses the data to construct a 71-bone intermediate rig for animation retargeting. The profile contains the edited rest geometry, joint hierarchy and settings needed to reproduce the rig. The distribution contains no original character meshes, textures, materials or complete models.

The permission covers the use and distribution described for Emote2VMD. The project's GPL grant applies to its original Python code. It does not relicense the Tda-derived data. This notice grants no general permission to reuse the data separately, to use it commercially or to redistribute it for other purposes. Check with the relevant rights holder before relying on permissions beyond the stated scope.

## Software and assets

- **Blender** provides the Python API, constraints and animation evaluation. The add-on uses the Python runtime and NumPy supplied by Blender.
- **FortnitePorting** provides the workflow for sending the character and emote to Blender. It runs separately.
- **Fortnite** is a property of Epic Games. Emote2VMD reads the armature supplied by the user. The source mapping contains FK bone names and parent relationships. The package includes no Fortnite models, animations or stored rest geometry.

These applications and libraries are distributed separately under their own terms. This project does not grant rights to third-party characters, models or motions supplied by users.

## Emote2VMD code

Copyright © 2026 Maruchan225. The original Python code is free software under the GNU General Public License, version 3 or any later version (`GPL-3.0-or-later`). It is provided without warranty. See [LICENSE](LICENSE) for the full terms.
