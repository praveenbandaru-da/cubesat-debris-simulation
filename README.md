# CubeSat and Orbital Debris Simulation

A standalone prototype that models a configurable 4U reference CubeSat in low Earth orbit, screens real CelesTrak debris data for close approaches, and plays the result back in Blender. Python does all orbital calculations, screening and ranking with true (unscaled) distances. Blender only plays back precomputed results.

## Contents

1. [Quick start](#quick-start)
2. [Results at a glance](#results-at-a-glance)
3. [Project structure](#project-structure)
4. [Setup and run](#setup-and-run)
5. [Configuration](#configuration)
6. [Conventions](#conventions)
7. [Method](#method)
8. [Output files](#output-files)
9. [Blender scene](#blender-scene)
10. [Validation](#validation)
11. [Assumptions](#assumptions)
12. [Limitations](#limitations)
13. [Possible improvements](#possible-improvements)

## Quick start

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python src\run_pipeline.py          # all nine stages, about 31 s, writes outputs\run_summary.md
python -m pytest tests -v           # 22 tests
```

The TLE snapshot is already in `data/raw/`, so no download is needed. The full written solution is in `CubeSat_Debris_Solution_Report.pdf`.

## Results at a glance

**Data processing (frozen CelesTrak snapshot of three debris groups)**

| Group | Parsed | Rejected | After perigee-apogee screening |
|---|---|---|---|
| fengyun-1c-debris | 1989 | 0 | 1701 |
| cosmos-2251-debris | 582 | 0 | 321 |
| iridium-33-debris | 108 | 0 | 43 |
| **Total** | **2679** | **0** (0 duplicates) | **2065** (614 removed) |

Screening used a 50 km margin against a circular 800 km CubeSat orbit.

**Simulation**

- Start: 2026-12-09T20:36:25Z (newest TLE epoch in the snapshot), duration 3 days, step 60 s, 4321 steps.
- TLE epoch age at start: median 0.67 d, maximum 29.53 d; 152 objects are older than 7 d. No object produced an SGP4 error.
- Closest approach in the window: NORAD 36206 at 2.80 km. 191 objects come within 50 km.
- Ranking: the nearest-8 set changes at 4183 of 4320 steps.

**Ten smallest miss distances**

| NORAD ID | TCA (UTC) | Miss distance (km) | Relative speed at TCA (km/s) | TLE age at start (d) |
|---|---|---|---|---|
| 36206 | 2026-12-12 19:12:47 | 2.796 | 1.77 | 0.58 |
| 31757 | 2026-12-12 10:00:48 | 4.928 | 1.88 | 17.59 |
| 31338 | 2026-12-10 22:22:21 | 5.019 | 14.88 | 12.08 |
| 31348 | 2026-12-12 13:48:55 | 5.112 | 4.75 | 0.45 |
| 38168 | 2026-12-12 03:35:26 | 5.203 | 10.79 | 5.35 |
| 29920 | 2026-12-11 13:54:09 | 6.072 | 14.95 | 3.62 |
| 30530 | 2026-12-10 16:11:00 | 6.126 | 2.98 | 0.95 |
| 31212 | 2026-12-10 06:09:16 | 6.428 | 4.43 | 0.50 |
| 32111 | 2026-12-09 22:01:15 | 6.429 | 3.18 | 0.04 |
| 30346 | 2026-12-11 19:11:27 | 7.735 | 11.16 | 0.10 |

These are geometric results from TLE data for a simulated CubeSat. They are not collision-probability estimates (see Limitations).

**Flagging rule:** an object is flagged if its miss distance is at most `flag_miss_km` (50 km); if fewer than `flag_top_k` (3) qualify, the nearest three are flagged. Flagged objects get a higher-resolution telemetry CSV. 17 of the 191 flagged objects have TLEs older than 7 days at simulation start. Among the ten closest, 31757 and 31338 use TLEs 17.6 and 12.1 days old, so their miss distances are the least reliable.

**Playback:** 4321 frames at 24 fps = 180 s, i.e. 3 simulated days at 1440x speed. The demo video is the MP4 file in `outputs/`.

## Project structure

```
cubesat_debris/
├── README.md
├── CubeSat_Debris_Solution_Report.pdf
├── requirements.txt
├── config/scenario.yaml          scenario and all tunable parameters
├── data/raw/                     frozen CelesTrak TLE files and manifest.json
├── data/processed/               cleaned.csv, shortlist.csv, screened_out.csv
├── src/
│   ├── run_pipeline.py           runs all stages, writes outputs/run_summary.md
│   ├── download_tle.py           downloads TLE groups (keeps an existing snapshot)
│   ├── ingest.py                 parsing, validation, de-duplication, orbit sizes
│   ├── orbit_utils.py            constants, semi-major axis, perigee/apogee, period
│   ├── screening.py              perigee-apogee overlap screening
│   ├── propagate.py              SGP4 wrapper, common UTC time grid
│   ├── cubesat.py                reference CubeSat initial state and propagator
│   ├── proximity.py              relative states, TCA, ranking, CSV export
│   ├── make_playback.py          display-only transform and slot assignment
│   ├── make_context.py           Earth direction and orbit-plane data for Blender
│   ├── verify_close_pass.py      multi-method close-pass verification
│   ├── compare_runs.py           800 km vs 700 km orbit comparison
│   └── repro_check.py            re-run and hash comparison
├── blender/
│   ├── cubesat_debris.blend      scene (4U CubeSat, debris slots, camera)
│   ├── build_scene.py            builds the scene
│   ├── playback.py               frame-change playback and label check
│   ├── add_earth.py              Earth, orbit ring and star field (display only)
│   ├── boost_visibility.py       display sizes of CubeSat, debris and labels
│   └── animate_cubesat.py        optional cosmetic 360 deg spin of the CubeSat model (not an attitude simulation)
├── tests/                        22 automated tests
└── outputs/                      CSVs, reports, telemetry, video
```

## Setup and run

Requirements: Python 3.10+ and Blender (tested with 5.3.1). Windows commands are shown.

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

`requirements.txt` pins the versions used for the reported results (sgp4, numpy, scipy, pandas, pyyaml, pytest).

TLE data is stored once in `data/raw/` and then frozen. `python src\download_tle.py` keeps an existing snapshot and only records its fingerprint in `data/raw/manifest.json` (source URL, record count, SHA-256). Do not use `--force` when reproducing results, because CelesTrak data changes daily. The groups used are `fengyun-1c-debris`, `cosmos-2251-debris` and `iridium-33-debris`.

Run everything with one command:

```
python src\run_pipeline.py
```

Or run the stages in order from the project root:

```
python src\download_tle.py        manifest of the frozen snapshot
python src\ingest.py              data/processed/cleaned.csv, rejected.csv
python src\screening.py           data/processed/shortlist.csv
python src\propagate.py           SGP4 sample states and epoch-age report
python src\cubesat.py             outputs/cubesat_states_alt800.csv
python src\proximity.py           report, full-run CSV, telemetry CSVs
python src\make_playback.py       outputs/blender_playback.csv
python src\make_context.py        outputs/blender_context.csv
python src\verify_close_pass.py   outputs/close_pass_verification.csv
```

Evidence scripts:

```
python src\cubesat.py 700         second run with altitude 700 km
python src\compare_runs.py        outputs/orbit_comparison.csv
python src\repro_check.py         outputs/reproducibility_report.txt
python -m pytest tests -v         22 tests
```

## Configuration

All parameters are in `config/scenario.yaml`.

| Block | Parameter | Value | Meaning |
|---|---|---|---|
| screening | margin_km | 50 | added to the perigee-apogee overlap test |
| time | start_utc | auto | newest TLE epoch in the cleaned data (an ISO UTC time can be set instead) |
| time | duration_days / step_s | 3 / 60 | simulation window and time step |
| cubesat | altitude_km, ecc | 800, 0.0 | circular reference orbit |
| cubesat | inclination_deg, raan_deg, arg_latitude_deg | 85, 0, 0 | orbit plane and start position |
| cubesat | use_j2 | true | include Earth oblateness |
| cubesat | size_cm, mass_kg | 10x10x40, 6.0 | 4U form factor |
| proximity | top_n | 8 | nearest objects ranked at each step (5-10) |
| proximity | refine_below_km | 600 | coarse minima below this are refined |
| proximity | flag_miss_km / flag_top_k | 50 / 3 | flagging rule |
| proximity | telemetry_window_min / step_s | 30 / 5 | window around TCA and its step |
| display | d_min, d_max, rho0_km, rho_max_km | 3, 12, 10, auto | display-only distance transform |

To change the orbit, edit the `cubesat` block (or pass an altitude to `cubesat.py`) and rerun `proximity.py`, `make_playback.py` and `make_context.py`.

## Conventions

- **Time:** UTC, handled as Julian Date. All objects share one time grid.
- **Frame:** TEME (the native SGP4 output) for both the CubeSat and debris. Positions are never mixed between frames.
- **Units:** km and km/s.
- **Relative state:** relative position = debris minus CubeSat; relative velocity likewise.
- **Closing speed** = -d(rho)/dt = -(relative position . relative velocity) / separation. Positive when the objects approach, negative when they separate.
- **True direction:** the direction of each displayed debris is the true direction of the relative position vector in the TEME frame, not a body-fixed frame of the CubeSat.

## Method

1. **Ingest and validate.** Each TLE record must have two 69-character lines, correct line numbers, matching catalogue IDs, valid checksums (sum of digits, each `-` counts as 1, mod 10) and sane values (`0 <= e < 1`, positive mean motion). Records are merged after parsing and de-duplicated by NORAD ID, keeping the newest epoch.
2. **Orbit size.** `n = N * 2*pi / 86400`; `a = (mu/n^2)^(1/3)`; perigee radius `a(1-e)`, apogee radius `a(1+e)`, with `mu = 398600.4418 km^3/s^2` and `R_E = 6378.137 km`.
3. **Pre-propagation screening.** Keep an object if `r_p,deb - margin <= r_a,cube` and `r_a,deb + margin >= r_p,cube`. Inclination is deliberately ignored, so the filter is conservative.
4. **Debris propagation.** SGP4 (WGS-72, `sgp4` library) on the common UTC grid; samples with a non-zero error code become NaN.
5. **CubeSat propagation.** Two-body gravity plus J2, `a = -mu r/|r|^3 + a_J2`, integrated with DOP853 (rtol 1e-10). The initial state is built from altitude, inclination, RAAN and argument of latitude by rotating the in-plane state into TEME. The CubeSat is never derived from CelesTrak data.
6. **Separation, TCA and miss distance.** Separation `rho = |r_debris - r_cubesat|` on every grid step. Local minima of the 60 s series are refined with a bounded 1-D minimiser (1 ms tolerance) using exact SGP4 and the continuous CubeSat solution. Only minima below `refine_below_km` are refined, because at up to ~15 km/s a 60 s step can hide a pass by hundreds of km.
7. **Ranking.** At every step the objects are sorted by true `rho` and the nearest `top_n` are kept.
8. **Display transform (display only).** `d = d_min + (d_max - d_min) * log10(1 + rho/rho0) / log10(1 + rho_max/rho0)`, with `rho_max` = 1592.1 km (largest separation among ranked objects). The position is `d * u`, where `u` is the true unit direction. An object keeps its Blender slot while it stays in the top set.

## Output files

| File | Content |
|---|---|
| `data/raw/manifest.json` | source URL, record count and SHA-256 of each frozen TLE file |
| `data/processed/cleaned.csv` | validated, merged, de-duplicated records with orbit sizes |
| `data/processed/shortlist.csv` | 2065 records after screening |
| `outputs/run_summary.md` | counts, closest approaches and the ranked list at the start time |
| `outputs/cubesat_states_alt800.csv`, `..._alt700.csv` | CubeSat state over the window for two runs |
| `outputs/orbit_comparison.csv` | separation between the two runs at chosen times |
| `outputs/close_approach_report.csv` | per object: TCA (UTC), miss distance, relative speed, flagged |
| `outputs/full_run_states.csv` | per step and rank: UTC, CubeSat and debris position/velocity, relative state, separation, closing speed, rank (34568 rows) |
| `outputs/telemetry/telemetry_<id>.csv` | per flagged object, +/-30 min around TCA at 5 s: UTC, both states, relative position/velocity, separation, closing speed |
| `outputs/close_pass_verification.csv` | multi-method check of four close passes |
| `outputs/reproducibility_report.txt` | hashes before and after a re-run |
| `outputs/blender_playback.csv` | display positions, slots and labels (display layer only) |
| `outputs/blender_context.csv` | Earth direction and orbit-plane normal per frame (display only) |
| `outputs/blender_label_check.txt` | Blender label and position check against the CSV |

## Blender scene

1. Open Blender, go to the Scripting tab, open `blender/build_scene.py`, and run it. The scripts find the project folder from the location of the saved `.blend` file (`blender/cubesat_debris.blend`); if you start from an unsaved scene, **edit the fallback `PROJECT` path at the top of the script to your project folder**. It creates the 4U CubeSat (1:1:4 box with panels, enlarged for display), eight debris slots with labels, a camera and a "NOT TO SCALE" banner, and saves `blender/cubesat_debris.blend`.
2. Run `blender/playback.py`. A frame-change handler sets slot positions and labels from `outputs/blender_playback.csv` and shows the simulated UTC time. It also runs the label check.
3. Optional context objects: run `blender/add_earth.py` (Earth in its true direction, orbit ring in the true orbit plane, star field), then `blender/boost_visibility.py` to set display sizes. These are display only.
4. Look through the camera (View > Cameras > Active Camera, Material Preview shading) and press Space to play.
5. Render with Output Properties set to FFmpeg video (MPEG-4, H.264), then Render > Render Animation.

Handlers are not stored in the `.blend` file, so run `playback.py` (and `add_earth.py`) again after reopening it. Labels read `<NORAD ID> | <true distance> km`, taken directly from `true_distance_km`. Because the CubeSat stays at the origin of an inertial frame, the Earth and ring sweep around it once per orbit in this view.

## Validation

| Check | Result |
|---|---|
| TLE validation tests (valid, bad checksum, bad length, corrupted record in a file) | pass |
| De-duplication keeps the newest epoch per NORAD ID | pass |
| Screening tests, including the margin boundary | pass |
| SGP4 reference: Vallado satellite 00005 at t = 0 and 360 min | max position error 0.0000 m, max velocity error 0.0006 mm/s (rounding level of the published numbers) |
| SGP4 wrapper vs single-call SGP4; radius and speed vs vis-viva | pass |
| CubeSat: period closure, energy conservation (no J2), inclination, radius | pass |
| Changing the orbit changes the trajectory | altitude 800 km vs 700 km: 576.1 km apart after 1 h, 3880.6 km after 3 d; periods 100.87 min vs about 98.8 min |
| Closing-speed sign and range-rate consistency | pass |
| TCA vs 0.05 s fine scan | pass |
| Verified close pass, NORAD 36206 (TLE 0.58 d old) | report 2.7964 km = fine scan = telemetry; closing speed +1.754 / -1.754 km/s before / after TCA |
| Verified close pass, NORAD 32111 (TLE 0.04 d old) | 6.4286 km in all three; +3.159 / -3.159 km/s |
| Verified close pass, NORAD 30346 (TLE 0.10 d old) | 7.7350 km in all three; +11.07 / -11.069 km/s |
| Verified close pass, NORAD 31338 (TLE 12.1 d old) | 5.0187 km in all three; +14.763 / -14.763 km/s. Verifies the method, not the data quality |
| Coarse 60 s scan alone | 39.2, 31.9, 26.4 and 61.3 km vs true 2.8, 6.4, 7.7 and 5.0 km, which is why minima are refined |
| Display scaling does not affect calculations | `full_run_states.csv` hash unchanged and true distances identical under two different display settings; display direction equals true direction to 1e-9 |
| Blender labels vs CSV | 0 mismatches (`outputs/blender_label_check.txt`) |
| Reproducibility | `repro_check.py` runs six stages twice on the same machine and the eight key outputs are byte-identical (SHA-256); also tested by `tests/test_reproducibility.py`. A run on a different operating system (Windows vs Linux) agreed within 0.004 s in TCA and 3e-7 km in states, with identical ranking, flags and miss distances; file hashes differ across systems only through line endings and last-digit floating-point differences |
| Full test suite | 22 passed |

## Assumptions

- The three CelesTrak groups are a representative set of LEO debris, merged after parsing.
- The CubeSat is a simulated test object on a circular orbit (800 km, 85 deg). Its parameters are the initial choice and were not tuned to produce a close approach.
- Mass 6 kg and size 10x10x40 cm describe the 4U model; neither affects the orbit calculation (no drag or radiation pressure).
- The simulation starts at the newest TLE epoch so that most objects are propagated forward.
- Mean-motion-derived perigee and apogee are approximate, so screening uses a 50 km margin.

## Limitations

- **TLE accuracy and age.** SGP4 position error grows with time from epoch. The median epoch age at start is 0.67 d, but 152 objects are older than 7 d (maximum 29.5 d), and the window extends 3 d further. A miss distance of a few km is a geometric result from this data, not a calibrated prediction.
- **Not a collision-probability analysis.** No covariance, object size or uncertainty is used.
- **Current catalogue only.** CelesTrak GP data lists objects tracked now, not the original breakup clouds.
- **Simplified CubeSat dynamics.** Circular start orbits only; two-body gravity plus J2; no atmospheric drag, solar radiation pressure or manoeuvres.
- **Screening ignores inclination and phase.** It is conservative; plane geometry is handled by the later 3-D distance calculation.
- **Time resolution.** The ranking uses a 60 s grid; passes between steps are found by refinement only when the coarse minimum is below 600 km.
- **Reference check scope.** The Vallado comparison covers one near-Earth case and shows that the wrapper reproduces the algorithm, not that SGP4 matches real positions.
- **Reproducibility scope.** Outputs are byte-identical when re-run on one machine with the same package versions (pinned in `requirements.txt`). Across operating systems they agree numerically (see Validation) but not byte for byte.
- **Display.** Distances are log-compressed, models and context objects are stylised, and the scene is marked "Not to scale". The nearest-8 set changes at nearly every step (12555 slot occupant changes over the run). The CubeSat model dimensions are set in the Blender script rather than read from the YAML file.

## Possible improvements

- Weight or filter flagged passes by TLE epoch age.
- Add a display-side minimum dwell time to reduce label churn, keeping the CSV ranking true.
- Add drag, elliptical start orbits and a scenario sweep over altitude, RAAN and argument of latitude.
- Add a second SGP4 implementation as an independent cross-check.
- Offer a CubeSat-centred orbital frame (radial, along-track, cross-track) as an additional display option.
