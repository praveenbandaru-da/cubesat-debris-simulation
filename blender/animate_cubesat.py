
import bpy
import math

# ---------------------------------
# CUBESAT ROTATION ANIMATION
# ---------------------------------

scene = bpy.context.scene

# Find existing CubeSat
cubesat = bpy.data.objects.get("CubeSat")

if cubesat is None:
    raise RuntimeError(
        "CubeSat not found. Run build_scene.py first."
    )

START = scene.frame_start
END = scene.frame_end
MID = (START + END) // 2

# Use XYZ Euler rotation
cubesat.rotation_mode = "XYZ"

# Remove previous rotation animation, if any
if cubesat.animation_data:
    cubesat.animation_data_clear()

# Frame 1: initial orientation
scene.frame_set(START)
cubesat.rotation_euler = (
    math.radians(0),
    math.radians(0),
    math.radians(0)
)
cubesat.keyframe_insert(
    data_path="rotation_euler",
    frame=START,
    group="CubeSat Rotation"
)

# Middle: rotate 180 degrees with gentle tilt
scene.frame_set(MID)
cubesat.rotation_euler = (
    math.radians(8),
    math.radians(-5),
    math.radians(180)
)
cubesat.keyframe_insert(
    data_path="rotation_euler",
    frame=MID,
    group="CubeSat Rotation"
)

# Final: complete 360-degree rotation
scene.frame_set(END)
cubesat.rotation_euler = (
    math.radians(0),
    math.radians(0),
    math.radians(360)
)
cubesat.keyframe_insert(
    data_path="rotation_euler",
    frame=END,
    group="CubeSat Rotation"
)

# Return to beginning
scene.frame_set(START)

print("CubeSat rotation animation created!")
print(f"Start frame: {START}")
print(f"Middle frame: {MID}")
print(f"End frame: {END}")