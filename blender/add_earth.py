
import bpy
import bmesh
import csv
import math
import random
from pathlib import Path

from bpy.app.handlers import persistent
from mathutils import Vector

PROJECT = Path(bpy.data.filepath).resolve().parent.parent if bpy.data.filepath else Path(r"C:\Users\ramub\OneDrive\Desktop\cubesat_debris")
CONTEXT = PROJECT / "outputs" / "blender_context.csv"

EARTH_R = 20.0        # display radius (not to scale)
EARTH_D = 50.0        # display distance of Earth centre = orbit ring radius
CAM_DIST = 42.0
OMEGA_E = 7.2921159e-5   # Earth rotation rate, rad/s

# ---- load per-frame context ----
CTX = {}
with open(CONTEXT, newline="") as f:
    for r in csv.DictReader(f):
        CTX[int(r["frame"])] = {
            "t_s": float(r["t_s"]),
            "nadir": (float(r["nadir_x"]), float(r["nadir_y"]), float(r["nadir_z"])),
            "normal": (float(r["normal_x"]), float(r["normal_y"]), float(r["normal_z"])),
        }

F0, F1 = min(CTX), max(CTX)

scene = bpy.context.scene

try:
    cam = bpy.data.objects["Camera"]
except KeyError:
    raise RuntimeError("Run build_scene.py first")

# ---- remove previous copies so the script can be re-run ----
for name in ("EarthLabel", "Earth", "EarthRig", "OrbitRing", "Stars"):
    o = bpy.data.objects.get(name)
    if o:
        bpy.data.objects.remove(o, do_unlink=True)


def emission_mat(name, rgba, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()

    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = rgba
    em.inputs["Strength"].default_value = strength

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    return m


def earth_mat():
    m = bpy.data.materials.new("EarthMat")
    m.use_nodes = True
    nt = m.node_tree

    bsdf = nt.nodes.get("Principled BSDF")

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    noise.inputs["Detail"].default_value = 8.0

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    el = ramp.color_ramp.elements

    el[0].position = 0.45
    el[0].color = (0.02, 0.10, 0.45, 1)

    el[1].position = 0.55
    el[1].color = (0.10, 0.35, 0.12, 1)

    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    return m


# ---- stars: emissive quads on a large sphere ----
def make_stars(n=1800, radius=450.0, seed=7):
    rnd = random.Random(seed)
    bm = bmesh.new()

    for _ in range(n):
        v = Vector((
            rnd.gauss(0, 1),
            rnd.gauss(0, 1),
            rnd.gauss(0, 1)
        )).normalized()

        a = Vector((0, 0, 1)) if abs(v.z) < 0.9 else Vector((1, 0, 0))

        t1 = v.cross(a).normalized()
        t2 = v.cross(t1).normalized()

        s = rnd.uniform(0.5, 1.4)
        p = v * radius

        verts = [
            bm.verts.new(p + (t1 * dx + t2 * dy) * s)
            for dx, dy in (
                (-1, -1),
                (1, -1),
                (1, 1),
                (-1, 1)
            )
        ]

        bm.faces.new(verts)

    mesh = bpy.data.meshes.new("StarsMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Stars", mesh)
    scene.collection.objects.link(obj)

    obj.data.materials.append(
        emission_mat("StarMat", (1, 1, 1, 1), 4.0)
    )

    return obj


# ---- create stars and store the object reference ----
stars_obj = make_stars()


# ---- Earth: rig (moves) -> sphere (spins) and label ----
bpy.ops.object.empty_add(location=(0, 0, -EARTH_D))

earth_rig = bpy.context.active_object
earth_rig.name = "EarthRig"

bpy.ops.mesh.primitive_uv_sphere_add(
    radius=EARTH_R,
    segments=64,
    ring_count=32,
    location=(0, 0, 0)
)

earth_mesh = bpy.context.active_object
earth_mesh.name = "Earth"

try:
    bpy.ops.object.shade_smooth()
except Exception:
    pass

earth_mesh.data.materials.append(earth_mat())
earth_mesh.parent = earth_rig


bpy.ops.object.text_add(location=(0, 0, EARTH_R + 3))

elabel = bpy.context.active_object
elabel.name = "EarthLabel"
elabel.data.body = "EARTH (direction true, size not to scale)"
elabel.data.size = 1.6
elabel.data.align_x = "CENTER"

tm = bpy.data.materials.get("TextWhite")

if tm:
    elabel.data.materials.append(tm)

elabel.parent = earth_rig

cr = elabel.constraints.new("COPY_ROTATION")
cr.target = cam


# ---- orbit ring: passes through the CubeSat at the origin ----
bpy.ops.mesh.primitive_torus_add(
    major_radius=EARTH_D,
    minor_radius=0.12,
    major_segments=180,
    minor_segments=8
)

ring = bpy.context.active_object
ring.name = "OrbitRing"
ring.rotation_mode = "QUATERNION"

ring.data.materials.append(
    emission_mat("OrbitMat", (0.2, 0.8, 1.0, 1), 2.0)
)


# ---- camera on the orbit normal (tilted 25 deg) ----
c1 = CTX[F0]

n0 = Vector(c1["normal"])
p0 = Vector(c1["nadir"])

cam_dir = (
    n0 * math.cos(math.radians(25))
    + p0 * math.sin(math.radians(25))
).normalized()

cam.location = cam_dir * CAM_DIST
cam.data.clip_end = 3000


# ---- slightly larger debris labels for the new camera distance ----
for i in range(1, 9):
    lab = bpy.data.objects.get(f"Label_{i}")

    if lab:
        lab.data.size = 0.4


# ---- Earth, orbit and star animation ----
@persistent
def cubesat_earth(scn, depsgraph=None):

    f = max(F0, min(F1, scn.frame_current))
    c = CTX[f]

    # Move Earth and orbit ring
    center = Vector(c["nadir"]) * EARTH_D

    earth_rig.location = center
    ring.location = center

    ring.rotation_quaternion = Vector(
        c["normal"]
    ).to_track_quat("Z", "Y")

    # Earth rotation
    earth_mesh.rotation_euler[2] = OMEGA_E * c["t_s"]

    # Slight star background movement
    progress = (f - F0) / max(1, F1 - F0)

    stars_obj.rotation_euler[2] = math.radians(1.5) * progress


# ---- register frame-change handler safely ----
for h in list(bpy.app.handlers.frame_change_pre):

    if getattr(h, "__name__", "") == "cubesat_earth":
        bpy.app.handlers.frame_change_pre.remove(h)

bpy.app.handlers.frame_change_pre.append(cubesat_earth)


# ---- set initial frame ----
scene.frame_set(1)

print("Earth, orbit ring and moving star field added")
print("Star background drift: 1.5 degrees")
