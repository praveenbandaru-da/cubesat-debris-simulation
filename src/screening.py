from pathlib import Path

import pandas as pd
import yaml
from orbit_utils import RE_KM, perigee_apogee_radius


def cubesat_shell(cs):
    a = RE_KM + cs["altitude_km"]
    return perigee_apogee_radius(a, cs.get("ecc", 0.0))


def screen(df, cube_rp, cube_ra, margin_km):
    """Keep debris whose perigee-apogee shell overlaps the CubeSat's shell."""
    keep = (df["perigee_km"] - margin_km <= cube_ra) & (df["apogee_km"] + margin_km >= cube_rp)
    return df[keep].copy(), df[~keep].copy()


def main(cfg_path="config/scenario.yaml"):
    cfg = yaml.safe_load(open(cfg_path))
    out = Path(cfg["ingest"]["processed_dir"])
    margin = cfg["screening"]["margin_km"]

    df = pd.read_csv(out / "cleaned.csv")
    rp, ra = cubesat_shell(cfg["cubesat"])
    kept, dropped = screen(df, rp, ra, margin)

    print(f"CubeSat shell: perigee {rp - RE_KM:.1f} km, apogee {ra - RE_KM:.1f} km altitude")
    print(f"margin: {margin} km")
    print(f"before screening: {len(df)}")
    print(f"after screening : {len(kept)}")
    print(f"removed         : {len(dropped)}")
    print("--- per source group (before -> after) ---")
    before = df.groupby("source_group").size()
    after = kept.groupby("source_group").size()
    for g in before.index:
        print(f"{g}: {before[g]} -> {int(after.get(g, 0))}")

    kept.to_csv(out / "shortlist.csv", index=False)
    dropped.to_csv(out / "screened_out.csv", index=False)
    print(f"wrote {out / 'shortlist.csv'}")


if __name__ == "__main__":
    main()