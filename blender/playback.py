import bpy
import csv
import math
from pathlib import Path
from bpy.app.handlers import persistent

PROJECT = Path(bpy.data.filepath).resolve().parent.parent if bpy.data.filepath else Path(r"C:\Users\ramub\OneDrive\Desktop\cubesat_debris")
PLAYBACK = PROJECT / "outputs" / "blender_playback.csv"
N_SLOTS = 8

# ---- load precomputed results (frame -> slot -> row) ----
DATA = {}
with open(PLAYBACK, newline="") as f:
    for r in csv.DictReader(f):
        DATA.setdefault(int(r["frame"]), {})[int(r["slot"])] = r
frames = sorted(DATA)

scene = bpy.context.scene
first_a = next(iter(DATA[frames[0]].values()))
first_b = next(iter(DATA[frames[1]].values()))
SPEEDUP = (float(first_b["t_s"]) - float(first_a["t_s"])) * scene.render.fps

try:
    slots = {i: bpy.data.objects[f"Slot_{i}"] for i in range(1, N_SLOTS + 1)}
    labels = {i: bpy.data.objects[f"Label_{i}"] for i in range(1, N_SLOTS + 1)}
    cam = bpy.data.objects["Camera"]
except KeyError as e:
    raise RuntimeError(f"Scene object {e} not found - run build_scene.py first")

# ---- UTC / speed label, fixed in the camera view (top-left) ----
if "TimeLabel" in bpy.data.objects:
    tl = bpy.data.objects["TimeLabel"]
else:
    bpy.ops.object.text_add(location=(-4.6, 2.4, -10))
    tl = bpy.context.active_object
    tl.name = "TimeLabel"
    tl.data.size = 0.28
    tl.data.align_x = "LEFT"
    tl.parent = cam
    mat = bpy.data.materials.get("TextWhite")
    if mat:
        tl.data.materials.append(mat)


@persistent
def cubesat_playback(scn, depsgraph=None):
    f = max(frames[0], min(frames[-1], scn.frame_current))
    rows = DATA.get(f)
    if not rows:
        return
    for i in range(1, N_SLOTS + 1):
        r = rows.get(i)
        if r is None:
            slots[i].scale = (0.0, 0.0, 0.0)
            continue
        slots[i].scale = (1.0, 1.0, 1.0)
        slots[i].location = (float(r["disp_x"]), float(r["disp_y"]), float(r["disp_z"]))
        labels[i].data.body = r["label"]
    any_row = next(iter(rows.values()))
    tl.data.body = f"{any_row['utc'][:19].replace('T', ' ')} UTC   |   {SPEEDUP:.0f}x speed"


for h in list(bpy.app.handlers.frame_change_pre):
    if getattr(h, "__name__", "") == "cubesat_playback":
        bpy.app.handlers.frame_change_pre.remove(h)
bpy.app.handlers.frame_change_pre.append(cubesat_playback)


def verify_labels(samples=10):
    sc = bpy.context.scene
    step = max(1, (frames[-1] - frames[0]) // samples)
    ok = bad = 0
    problems = []
    checked = []
    for f in range(frames[0], frames[-1] + 1, step):
        sc.frame_set(f)
        checked.append(f)
        for i, r in DATA[f].items():
            body = labels[i].data.body
            d = math.sqrt(sum(v * v for v in slots[i].location))
            good = body == r["label"] and abs(d - float(r["display_distance"])) < 1e-4
            if good:
                ok += 1
            else:
                bad += 1
                problems.append(f"frame {f} slot {i}: '{body}' vs '{r['label']}'")
    msg = (f"Blender vs CSV check: {ok} ok, {bad} mismatches "
           f"over {len(checked)} frames ({checked[0]}..{checked[-1]})")
    print(msg)
    out = PROJECT / "outputs" / "blender_label_check.txt"
    out.write_text(msg + "\n" + "\n".join(problems) + "\n")
    sc.frame_set(1)


verify_labels(10)
print(f"playback ready: {len(frames)} frames, {SPEEDUP:.0f}x speed")