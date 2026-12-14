from pathlib import Path

import numpy as np
import pandas as pd

RE_KM = 6378.137


def build_context(full):
    """Per-frame nadir direction and orbit-plane normal from the true CubeSat state."""
    top = full[full["rank"] == 1].sort_values("t_s").reset_index(drop=True)
    r = top[["cubesat_x_km", "cubesat_y_km", "cubesat_z_km"]].values
    v = top[["cubesat_vx_kms", "cubesat_vy_kms", "cubesat_vz_kms"]].values
    rn = np.linalg.norm(r, axis=1)
    nadir = -r / rn[:, None]
    h = np.cross(r, v)
    normal = h / np.linalg.norm(h, axis=1)[:, None]
    return pd.DataFrame({
        "frame": np.arange(1, len(top) + 1),
        "t_s": top["t_s"].values,
        "utc": top["utc"].values,
        "altitude_km": rn - RE_KM,
        "nadir_x": nadir[:, 0], "nadir_y": nadir[:, 1], "nadir_z": nadir[:, 2],
        "normal_x": normal[:, 0], "normal_y": normal[:, 1], "normal_z": normal[:, 2],
    })


def main():
    full = pd.read_csv("outputs/full_run_states.csv")
    ctx = build_context(full)
    ctx.to_csv("outputs/blender_context.csv", index=False)
    print(f"frames: {len(ctx)}")
    print(f"altitude range: {ctx.altitude_km.min():.1f} .. {ctx.altitude_km.max():.1f} km")
    print("wrote outputs/blender_context.csv")


if __name__ == "__main__":
    main()