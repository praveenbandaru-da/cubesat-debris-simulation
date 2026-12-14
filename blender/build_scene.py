import bpy
import csv
from pathlib import Path

PROJECT = Path(bpy.data.filepath).resolve().parent.parent if bpy.data.filepath else Path(r"C:\Users\ramub\OneDrive\Desktop\cubesat_debris")
PLAYBACK = PROJECT / "outputs" / "blender_playback.csv"
N_SLOTS = 8
FPS = 24

# ---- read frame count from the playback file ----
last_frame = 1
with open(PLAYBACK, newline="") as f:
    for row in csv.DictReader(f):
        last_frame = max(last_frame, int(row["frame"]))

# ---- clean scene ----
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()


def make_mat(name, rgba):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
    m.diffuse_color = rgba
    return m


mat_body = make_mat("CubeSatBody", (0.75, 0.78, 0.82, 1))
mat_panel = make_mat("SolarPanel", (0.05, 0.12, 0.45, 1))
mat_debris = make_mat("Debris", (0.9, 0.45, 0.15, 1))
mat_text = make_mat("TextWhite", (1, 1, 1, 1))


def make_box(name, dims, loc, mat, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = dims
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    return o


def make_text(name, body, size, loc, parent=None):
    bpy.ops.object.text_add(location=loc)
    t = bpy.context.active_object
    t.name = name
    t.data.body = body
    t.data.size = size
    t.data.align_x = "CENTER"
    t.data.materials.append(mat_text)
    if parent:
        t.parent = parent
    return t


# ---- 4U CubeSat at the origin (10 x 10 x 40 cm -> 1:1:4), display size only ----
cubesat = make_box("CubeSat", (0.3, 0.3, 1.2), (0, 0, 0), mat_body)
make_box("Panel_L", (0.9, 0.02, 1.0), (-0.6, 0, 0), mat_panel, cubesat)
make_box("Panel_R", (0.9, 0.02, 1.0), (0.6, 0, 0), mat_panel, cubesat)
# child positions are local, and the parent scale applies, so compensate:
for n in ("Panel_L", "Panel_R"):
    p = bpy.data.objects[n]
    p.scale = (3.0, 0.07, 0.83)
    p.location = (-2.0 if n == "Panel_L" else 2.0, 0, 0)

# ---- camera ----
bpy.ops.object.empty_add(location=(0, 0, 0))
target = bpy.context.active_object
target.name = "CameraTarget"
bpy.ops.object.camera_add(location=(20, -24, 14))
cam = bpy.context.active_object
cam.name = "Camera"
cam.data.lens = 35
trk = cam.constraints.new("TRACK_TO")
trk.target = target
trk.track_axis = "TRACK_NEGATIVE_Z"
trk.up_axis = "UP_Y"
bpy.context.scene.camera = cam

# ---- "Not to scale" banner, fixed in the camera view ----
banner = make_text("NotToScale", "NOT TO SCALE", 0.5, (0, -2.5, -10), cam)

# ---- debris slots: empty (moves) -> mesh + label (children) ----
shapes = [(0.5, 0.35, 0.3), (0.4, 0.4, 0.25), (0.55, 0.3, 0.3), (0.35, 0.45, 0.3),
          (0.5, 0.4, 0.2), (0.3, 0.3, 0.5), (0.45, 0.35, 0.35), (0.4, 0.5, 0.25)]
for i in range(N_SLOTS):
    bpy.ops.object.empty_add(location=(3.0 + i, 0, 0))
    slot = bpy.context.active_object
    slot.name = f"Slot_{i + 1}"
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.5, location=(0, 0, 0))
    d = bpy.context.active_object
    d.name = f"Debris_{i + 1}"
    d.scale = shapes[i % len(shapes)]
    d.data.materials.append(mat_debris)
    d.parent = slot
    lab = make_text(f"Label_{i + 1}", "ID | km", 0.3, (0, 0, 0.9), slot)
    cr = lab.constraints.new("COPY_ROTATION")
    cr.target = cam

# ---- world, light, render settings ----
world = bpy.data.worlds["World"] if "World" in bpy.data.worlds else bpy.data.worlds.new("World")
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.01, 0.01, 0.03, 1)
bpy.context.scene.world = world

bpy.ops.object.light_add(type="SUN", location=(10, -10, 20))
bpy.context.active_object.data.energy = 4.0

sc = bpy.context.scene
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.fps = FPS
sc.frame_start = 1
sc.frame_end = last_frame
sc.render.resolution_x = 1280
sc.render.resolution_y = 720

out = PROJECT / "blender" / "cubesat_debris.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(out))
print(f"scene built: {N_SLOTS} slots, frames 1-{last_frame}, saved {out}")