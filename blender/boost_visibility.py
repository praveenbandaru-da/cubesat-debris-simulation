import bpy

CUBESAT_K = 1.6   # CubeSat display scale factor
DEBRIS_K = 1.3  # debris display scale factor
LABEL_SIZE = 0.4    # label text size
CAM_DIST = 38.0      # camera distance from the CubeSat (display units)
N_SLOTS = 8


def glow(mat_name, rgba, strength):
    mat = bpy.data.materials.get(mat_name)
    if not mat or not mat.node_tree:
        return
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if not bsdf:
        return
    for key in ("Emission Color", "Emission"):
        if key in bsdf.inputs:
            bsdf.inputs[key].default_value = rgba
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = strength


# CubeSat: panels are children, so they scale with the body
cs = bpy.data.objects["CubeSat"]
cs.scale = (0.3 * CUBESAT_K, 0.3 * CUBESAT_K, 1.2 * CUBESAT_K)

# Debris and labels
for i in range(1, N_SLOTS + 1):
    d = bpy.data.objects.get(f"Debris_{i}")
    if d:
        if "base_scale" not in d:
            d["base_scale"] = tuple(d.scale)      # remember the original size once
        b = d["base_scale"]
        d.scale = (b[0] * DEBRIS_K, b[1] * DEBRIS_K, b[2] * DEBRIS_K)
    lab = bpy.data.objects.get(f"Label_{i}")
    if lab:
        lab.data.size = LABEL_SIZE
        lab.location = (0, 0, 0.5 * DEBRIS_K + 0.5)

# brighter materials
glow("CubeSatBody", (0.85, 0.9, 1.0, 1), 0.6)
glow("Debris", (1.0, 0.45, 0.1, 1), 1.0)

# camera closer, light stronger
cam = bpy.data.objects["Camera"]
cam.location = cam.location.normalized() * CAM_DIST
for o in bpy.data.objects:
    if o.type == "LIGHT":
        o.data.energy = max(o.data.energy, 6.0)

bpy.context.scene.frame_set(bpy.context.scene.frame_current)
print("visibility boosted")