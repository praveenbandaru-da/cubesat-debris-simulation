from pathlib import Path

import numpy as np
import pandas as pd
import yaml


def display_distance(rho, d_min, d_max, rho0, rho_max):
    """Display-only monotonic compression of true distance (km) to scene units."""
    rho = np.minimum(rho, rho_max)
    num = np.log10(1.0 + rho / rho0)
    den = np.log10(1.0 + rho_max / rho0)
    return d_min + (d_max - d_min) * num / den


def assign_slots(ids_by_step, n):
    """Persistent slots: an object keeps its slot while it stays in the top set."""
    slots = [None] * n
    out = []
    for ids in ids_by_step:
        cur = set(ids)
        for s in range(n):
            if slots[s] is not None and slots[s] not in cur:
                slots[s] = None
        placed = {x for x in slots if x is not None}
        newcomers = [i for i in ids if i not in placed]
        for s in range(n):
            if slots[s] is None and newcomers:
                slots[s] = newcomers.pop(0)
        out.append(list(slots))
    return out


def build_playback(full, n, disp):
    full = full.sort_values(["t_s", "rank"]).reset_index(drop=True)
    nsteps = len(full) // n
    assert len(full) == nsteps * n, "each step must have exactly top_n rows"

    ids = full["norad_id"].values.reshape(nsteps, n)
    names = full["name"].values.reshape(nsteps, n)
    rel = full[["rel_x_km", "rel_y_km", "rel_z_km"]].values.reshape(nsteps, n, 3)
    sep = full["separation_km"].values.reshape(nsteps, n)
    clo = full["closing_speed_kms"].values.reshape(nsteps, n)
    ts = full["t_s"].values.reshape(nsteps, n)[:, 0]
    utc = full["utc"].values.reshape(nsteps, n)[:, 0]

    auto = str(disp["rho_max_km"]).lower() == "auto"
    rho_max = float(sep.max()) if auto else float(disp["rho_max_km"])
    dd = display_distance(sep, disp["d_min"], disp["d_max"], disp["rho0_km"], rho_max)
    unit = rel / sep[..., None]            # true direction, unchanged
    pos = unit * dd[..., None]

    slots = assign_slots(ids.tolist(), n)
    rows = []
    for t in range(nsteps):
        for s in range(n):
            nid = slots[t][s]
            if nid is None:
                continue
            j = int(np.where(ids[t] == nid)[0][0])
            rows.append({
                "frame": t + 1, "t_s": ts[t], "utc": utc[t], "slot": s + 1,
                "norad_id": int(nid), "name": names[t, j], "rank": j + 1,
                "true_distance_km": sep[t, j], "closing_speed_kms": clo[t, j],
                "display_distance": dd[t, j],
                "disp_x": pos[t, j, 0], "disp_y": pos[t, j, 1], "disp_z": pos[t, j, 2],
                "label": f"{int(nid)} | {sep[t, j]:.1f} km",
            })
    out = pd.DataFrame(rows)
    out.attrs["rho_max"] = rho_max
    return out


def main(cfg_path="config/scenario.yaml"):
    cfg = yaml.safe_load(open(cfg_path))
    n = cfg["proximity"]["top_n"]
    disp = cfg["display"]
    full = pd.read_csv("outputs/full_run_states.csv")
    pb = build_playback(full, n, disp)
    pb.to_csv("outputs/blender_playback.csv", index=False)

    frames = int(pb["frame"].max())
    slot_changes = int((pb.sort_values(["slot", "frame"]).groupby("slot")["norad_id"]
                        .apply(lambda s: (s != s.shift()).sum() - 1)).sum())
    print(f"frames: {frames}  playback at {disp['fps']} fps = {frames / disp['fps']:.0f} s")
    print(f"rho_max used: {pb.attrs['rho_max']:.1f} km")
    print(f"slot occupant changes over the run: {slot_changes}")
    print("wrote outputs/blender_playback.csv")


if __name__ == "__main__":
    main()