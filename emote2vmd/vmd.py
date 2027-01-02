"""Write a bone-only VMD in profile order."""
from contextlib import contextmanager
import math
import os
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

from mathutils import Vector

from .profile import CENTER, DATA, OFFSETS, SIDES, check
from .solver import local

ORDER = tuple((bone, label.encode("cp932")) for bone, label in DATA["export"].items())
TRANSLATED = {CENTER, *OFFSETS, *(s.toe_ik for s in SIDES)}
LINEAR = bytes([20]*8 + [107]*8)*4
RECORD = struct.Struct("<15sI7f64s")


@contextmanager
def destination(path):
    """Check the destination before sampling and commit only a complete file."""
    path = Path(path)
    check(path.is_absolute() and path.suffix.lower() == ".vmd" and path.parent.is_dir(),
          "Choose a .vmd file in an existing folder")
    if os.name == 'nt':
        check(not os.path.isreserved(path.name), "Choose a filename that is not reserved on Windows")
    check(not os.path.lexists(path), f"File already exists ({path.name}). Choose a new name")
    tmp = NamedTemporaryFile(dir=path.parent, prefix=".emote2vmd_", suffix=".tmp", delete=False)
    try:
        with tmp:
            yield tmp
            tmp.flush()
            os.fsync(tmp.fileno())
        # Both operations fail if another file appeared during conversion.
        if os.name == "nt":
            os.rename(tmp.name, path)
        else:
            os.link(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def write(fp, scene, m):
    count = scene.frame_end - scene.frame_start + 1
    frames = count + int(m["C_Ciclo"])
    prev = {}
    first = {}
    moving = False
    fp.write(struct.pack("<30s20sI", b"Vocaloid Motion Data 0002", b"MMD", len(ORDER)*frames))
    for t in range(frames):
        scene.frame_set(scene.frame_start + t % count)
        for name, encoded in ORDER:
            p = m.pose.bones[name]
            mat = local(m, p)
            rot = p.bone.matrix_local.to_3x3()
            v = rot @ mat.translation * 10 if name in TRANSLATED else (0,0,0)
            q = mat.to_quaternion().normalized()
            x, y, z = rot @ Vector((q.x, q.y, q.z))
            a = (-x, -z, -y, q.w)
            if name in prev and sum(l*r for l,r in zip(a, prev[name])) < 0:
                a = tuple(-l for l in a)
            prev[name] = a
            if not t:
                first[name] = (*v,*a)
            elif t < count and not moving:
                moving = any(abs(x-y)>1e-5 for x,y in zip(first[name],(*v,*a)))
            if not all(map(math.isfinite, (*v, *a))):
                raise ValueError(f"{name} · non-finite value at VMD frame {t}")
            fp.write(RECORD.pack(encoded, t, v[0], v[2], v[1], *a, LINEAR))
    check(moving, "Static pose. Send an emote from FortnitePorting or check the range")
    fp.write(bytes(20))
