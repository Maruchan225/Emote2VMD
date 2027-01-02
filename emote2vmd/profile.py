"""MMD calibration, FK parent names, solver settings and channel definitions."""
import json
from pathlib import Path
from typing import NamedTuple

DATA = json.loads(Path(__file__).with_name("profile_d.json").read_text(encoding="utf8"))
CENTER = "センター"
SPINE = "上半身"
CHEST = "上半身2"
OPTIONS = {"Puntas": 1., "Brazos": .45, "Rodillas": .65, "Columna": .20}
OFFSETS = DATA["offsets"]


class Side(NamedTuple):
    thigh: str
    knee: str
    ankle: str
    foot_ik: str
    toe_ik: str
    arm: str
    twist: str
    foot_f: str
    ball_f: str


SIDES = (
    Side("足.L", "ひざ.L", "足首.L", "足ＩＫ.L", "つま先ＩＫ.L",
         "腕.L", "腕捩.L", "foot_l", "ball_l"),
    Side("足.R", "ひざ.R", "足首.R", "足ＩＫ.R", "つま先ＩＫ.R",
         "腕.R", "腕捩.R", "foot_r", "ball_r"),
)
FIELDS = {CENTER: "location", SPINE: "rotation_quaternion"}
for side in SIDES:
    FIELDS[side.toe_ik] = "location"
    for name in (side.arm, side.twist, side.thigh):
        FIELDS[name] = "rotation_quaternion"


class Rig(NamedTuple):
    m: object
    f: object
    sampled: list
    knees: list


def check(ok, message):
    if not ok:
        raise ValueError(message)
