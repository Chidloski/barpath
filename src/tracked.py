"""Track a video once, cache it to CSV, and SHOW whether the tracking is usable.

Added 2026-08-07 (C31) on the owner's instruction, and it fixes two problems
that turned out to be the same problem.

**Re-tracking is the dominant cost of every analysis.** A clip takes 1-2 minutes
to decode and track, `metrics.resolve_path` did it afresh on every call, and a
comparison that scores one capture two ways paid for it twice. Whole sessions
here have been spent waiting on ffmpeg.

**And nobody ever looked at the tracking.** That is the expensive half. Two of
the four squat clips have been reporting 14 and 24 cm of travel for 65-70 cm
squats — the tracker locked onto a rack upright and a floor fixture, with two
static points pinning the fit so coverage read 96.7-97.8% and the whole-clip
residual 1.11-1.12 px (D2, 2026-08-07). Every summary statistic said healthy.
A human glancing at the path for two seconds would have caught it immediately,
and no human had ever been shown one.

So the protocol is now: **the moment a video is supplied, track it, write the
path to CSV beside the capture, and render a review figure.** The CSV is
committed, so the cost is paid once for the life of the repo rather than once
per analysis. The figure exists to be looked at by a person before any number
derived from that clip is believed.

The review figure
-----------------
One panel for the whole clip and one per rep, and **the reps are found from the
video alone** — no IMU, no sync, no `pipeline.run`. That is deliberate: this
figure has to be readable for a clip that has no paired capture at all, and it
must not inherit a segmentation error from the thing it exists to check. See
`video_reps`.

What the cache does NOT protect you from
----------------------------------------
**A cached path is only valid for the tracker code that produced it.** Change
anything under `src/vtrack/` — or `capture.py`, which supplies the lift and the
plate — and every CSV is stale, silently, in exactly the way this project keeps
getting hurt by. The header records the tracker, the git
commit and the time, so staleness is visible if you look — but nothing enforces
it. `refresh` and `force=True` exist for that; use them after any tracker
change, and re-render the figures.

The camera side is recorded here because it is not recoverable from the footage
by anything in this repo, and it matters: on bench and squat the camera is on
the lifter's right while the watch is on the left wrist, so the referee tracks
the plate on the OPPOSITE END OF THE BAR from the sensor. Bar tilt or an uneven
press is then scored as pipeline error. Deadlift is the only lift where camera
and watch are on the same side.
"""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import metrics, capture

# Which side of the lifter the camera stands on (owner, 2026-08-06). The watch
# is on the LEFT wrist throughout. Not derivable from the footage; recorded
# because it decides which end of the bar the referee is watching.
#
# **This is the per-LIFT default and it stopped being the whole answer on
# 2026-08-17 (H15).** `project.SCREEN_NORMAL_SIGN`'s derivation reads the video's
# image-right through this table to get an anatomical direction, so until a
# capture varied it, camera side was perfectly confounded with the lift and B4's
# whole chain was untestable. TASKS.md asked for a capture that varies it and
# `squat_145x4_2_20260817` is one — same lifter, same session, same plate, one
# thing changed. A per-lift table would have scored it through "right" and
# silently inverted its anatomical reference.
CAMERA_SIDE = {"deadlift": "left", "bench": "right", "squat": "right"}

# Captures filmed from the other side, keyed by a substring of the clip stem.
# Same shape as `capture.CALIBRATED_SESSIONS` and `STICKER_PLATE_DIAMETER_M`:
# an exception table, because the default is right far more often than not and
# an entry per capture would rot. **An entry here is the owner's statement about
# where they stood, never an inference from the footage** — the whole value of
# this field is that it is external to the reconstruction.
CAMERA_SIDE_EXCEPTIONS = {"squat_145x4_2_20260817": "left"}

# THE FILENAME CONVENTION, and it OUTRANKS the table above (H45, 2026-08-25).
# The owner: *"from now on if the footage is filmed from the wrong angle i will
# add the angle into the filename with either l or r, only if it is filmed from
# the opposite side of what is normal"*.
#
# So a bare `l` or `r` token anywhere in the stem names the side outright:
# `squat_140x4_1_l_20260901.mov` is filmed from the lifter's LEFT. It is read
# LITERALLY rather than as "the opposite of normal", so a redundant marker is
# still correct and never inverts anything.
#
# **Why this exists at all.** `CAMERA_SIDE_EXCEPTIONS` is a hardcoded dict, so a
# capture arriving under the new convention would have scored through the
# per-lift default and rendered MIRRORED with nothing to say so — the exact
# silent failure this field exists to prevent. The convention moves the fact
# into the one place that always travels with the footage.
#
# A bare `l`/`r` cannot collide with the existing stems: every other token is a
# lift, a variant word, a weight like `140x4`, an index, or a date.
CAMERA_SIDE_TOKENS = {"l": "left", "r": "right"}


def camera_side(name: str | Path) -> str:
    """Which side the camera stood on for one capture. Filename, then table.

    Takes a clip or capture name rather than a lift, because the answer is a
    property of the capture. Raises on an unknown lift exactly as
    `capture.lift_of` does, rather than defaulting to a side — a silent default
    here mirrors the path and the mirror is invisible.

    Three sources, most specific first: a bare `l`/`r` token in the stem
    (`CAMERA_SIDE_TOKENS`, the owner's convention as of 2026-08-25), then
    `CAMERA_SIDE_EXCEPTIONS` for the captures that predate it, then the per-lift
    default. The filename wins because it is the owner's statement about where
    they stood, written at capture time and carried by the clip itself.
    """
    stem = Path(name).stem
    for token in stem.split("_"):
        if token in CAMERA_SIDE_TOKENS:
            return CAMERA_SIDE_TOKENS[token]
    for tag, side in CAMERA_SIDE_EXCEPTIONS.items():
        if tag in stem:
            return side
    return CAMERA_SIDE[capture.lift_of(name)]

# Per-frame columns written to the CSV. Anything else in the path dict is a
# scalar or a diagnostic and goes in the header, except the (N, 2) arrays which
# are dropped — they are reconstructible and would double the file.
FRAME_COLUMNS = ("t", "x", "height", "score", "n_markers", "residual_px",
                 "m_per_px_t", "circumradius_px", "axis_ratio", "angle",
                 # H30 (2026-08-22). `x`/`height` are the CONDITIONED path;
                 # these keep the tracker's raw output and the mask saying which
                 # samples were dropped, so the conditioning is reversible from
                 # the CSV alone and the review figure can draw what it removed.
                 "x_raw", "height_raw", "rejected")

# Scalars worth keeping. `calibration` is a nested dict and is flattened out.
SCALAR_KEYS = ("fps", "m_per_px", "travel_m", "plate_radius_px", "seed_frame",
               "perspective_shift_cm", "n_rim", "sticker_radius_m",
               # H30. Self-describing, so a cached read knows the path has
               # already been conditioned and does not smooth it a second time.
               "conditioned", "condemned", "n_rejected")


def _dataset(video: str | Path) -> Path:
    """The dataset root a clip belongs to — `data/` or `data_v2/`."""
    return Path(video).resolve().parents[1]


def csv_path(video: str | Path) -> Path:
    """Where the cached track for `video` lives, `<dataset>/tracked/<stem>.csv`.

    Beside the capture rather than in `analysis/`, because it is data derived
    from that dataset and belongs with it. These ARE committed — they are small
    (one row per frame, ~900 rows) and deterministic, and committing them is the
    whole point: the cost is paid once for the repo, not once per session.
    """
    return _dataset(video) / "tracked" / f"{Path(video).stem}.csv"


# Which subdirectory of `analysis/tracking/` a dataset's figures go in.
#
# **"v2" NAMES THE CORPUS, NOT THE TRACKER, and this comment used to say the
# opposite (corrected 2026-08-19, H21).** It read that `data/` was refereed by
# the plate template and `data_v2/` by "markers.py's conic", so the split was
# one referee per directory. That was true when C31 wrote it and has been false
# twice over since: `data/` and its tracker were deleted on 2026-08-14, and
# `data_v2/` has been refereed by `src/vtrack/` since the same day, so
# `analysis/tracking/v2/` has been holding vtrack's figures under a name the
# docs glossed as the markers' corpus. The name is still right — it is the
# directory `data_v2/` maps to — and the figures were NOT moved: they are the
# per-capture review gallery for the live corpus, keyed by dataset, and
# renaming them would break every path recorded in `TASKS.md` and on the board
# to fix a caption.
#
# **The figures are no longer COMMITTED, as of 2026-08-23.** `analysis/tracking/`
# is gitignored: a review figure regenerates from the cached CSV in seconds and
# nothing reads it back, so committing them cost forty PNGs of churn on every
# tracker change for no recoverable information. The protocol above is
# unchanged and still binding — render it, and LOOK at it.
#
# The mapping is kept rather than collapsed to the identity because
# `figure_path` falls back to the dataset's own directory name, so a third
# corpus lands somewhere obvious instead of silently joining this one.
DATASET_DIR = {"data_v2": "v2"}


def figure_path(video: str | Path, root: Path | None = None) -> Path:
    """Where the review figure for `video` lives, `analysis/tracking/v2/`.

    Split by dataset (C31, 2026-08-07) because the two datasets then held were
    scored by different referees and a shared directory hid that. One corpus and
    one referee are left; the split survives it because the directory names the
    DATASET. A dataset not in `DATASET_DIR` falls back to its own directory name
    rather than guessing, so a third corpus lands somewhere obvious instead of
    silently joining this one.
    """
    root = root or Path(__file__).resolve().parents[1] / "analysis" / "tracking"
    name = _dataset(video).name
    return Path(root) / DATASET_DIR.get(name, name) / f"{Path(video).stem}.png"


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                              cwd=Path(__file__).resolve().parents[1],
                              capture_output=True, text=True,
                              timeout=10).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def write(path: dict, video: str | Path, dest: Path | None = None) -> Path:
    """Write a tracked path dict to CSV. Header carries the scalars.

    The header is `# key = value` lines, which `read` parses back. It records
    the tracker, the git commit and the timestamp so a stale cache is visible to
    anyone who looks — see the module docstring on why nothing enforces it.
    """
    dest = Path(dest) if dest else csv_path(video)
    dest.parent.mkdir(parents=True, exist_ok=True)

    cols = [c for c in FRAME_COLUMNS
            if isinstance(path.get(c), np.ndarray) and path[c].ndim == 1]
    n = len(path["t"])
    data = np.column_stack([np.asarray(path[c], dtype=float) for c in cols])

    lines = [f"# video = {Path(video).name}",
             f"# tracker = {metrics.infer_tracker(video)}",
             f"# commit = {_git_commit()}",
             f"# generated = {datetime.now(timezone.utc):%Y-%m-%dT%H:%MZ}",
             f"# n_frames = {n}"]
    try:
        lines.append(f"# lift = {capture.lift_of(video)}")
        lines.append(f"# camera_side = {camera_side(video)}")
    except (ValueError, KeyError):
        pass
    for k in SCALAR_KEYS:
        v = path.get(k)
        if isinstance(v, (int, float, np.integer, np.floating)):
            lines.append(f"# {k} = {float(v):.12g}")
    lines.append(",".join(cols))
    # 12 significant figures, not 6. At 6 a cached score differed from a
    # fresh track by ~1.6e-3 cm — negligible against a 1 cm spec, but this
    # repo checks regressions by bit-identity and a cache that is silently
    # 0.1% different is exactly the kind of thing that costs a day.
    body = "\n".join(",".join(f"{v:.12g}" for v in row) for row in data)
    dest.write_text("\n".join(lines) + "\n" + body + "\n")
    return dest


def read(video: str | Path, src: Path | None = None) -> dict | None:
    """Read a cached track back, or None if there is no cache.

    Returns a dict shaped like `capture.bar_path` / `markers.bar_path` output —
    key-compatible by design, so `metrics.vs_truth` consumes it without knowing
    it came from disk. Keys absent from the CSV are simply absent; callers that
    need a tracker-specific diagnostic should track afresh.
    """
    src = Path(src) if src else csv_path(video)
    if not src.is_file():
        return None

    out: dict = {}
    header, names = [], None
    with src.open() as fh:
        for line in fh:
            if line.startswith("#"):
                header.append(line[1:].strip())
            else:
                names = [c.strip() for c in line.strip().split(",")]
                break
    if not names:
        return None
    for h in header:
        if "=" not in h:
            continue
        k, v = (p.strip() for p in h.split("=", 1))
        if k in SCALAR_KEYS:
            try:
                out[k] = float(v)
            except ValueError:
                pass
        else:
            out[k] = v

    arr = np.loadtxt(src, delimiter=",", skiprows=len(header) + 1, ndmin=2)
    if arr.size == 0:
        return None
    for i, name in enumerate(names):
        out[name] = arr[:, i]
    return out


def ensure(video: str | Path, force: bool = False, figure: bool = True) -> dict:
    """The protocol: track once, cache to CSV, render the review figure.

    Returns the path dict either way. `force=True` re-tracks and overwrites,
    which is what you do after changing a tracker — see the module docstring.

    `figure=False` skips the render, for callers that only want the numbers;
    the CSV is still written, because a cache that is sometimes not written is
    worse than no cache.
    """
    cached = None if force else read(video)
    if cached is not None:
        return cached

    # `use_cache=not force`, and the missing half of that is a defect this
    # function shipped with (found 2026-08-17, H14). Skipping the `read` above
    # is not enough: `resolve_path` defaults `use_cache=True` and reads the SAME
    # CSV, so `force=True` rewrote each cache from itself with a fresh commit
    # stamp and re-tracked nothing. `CLAUDE.md` tells agents to run
    # `run.py --track --force` after any change to a tracker, and H14's scale
    # change came back bit-identical because of this.
    path = metrics.resolve_path(video, use_cache=not force)
    write(path, video)
    if figure:
        try:
            render_figure(path, video)
        except Exception as exc:                       # pragma: no cover
            # A figure failure must not cost the caller its track. The CSV is
            # already on disk by this point, which is the part that matters.
            print(f"  {Path(video).name}: figure failed ({exc})")
    return path


def video_reps(path: dict, expected: int | None = None,
               min_frac: float = 0.12) -> list[tuple[int, int]]:
    """Rep windows found from the VIDEO ALONE — no IMU, no sync, no pipeline.

    Deliberately independent of `segment.py`: this figure exists to check the
    tracking, so it must not inherit a segmentation error from the thing it is
    checking, and it must work on a clip with no paired IMU capture.

    **A rep is bracketed by the extremum the set STARTS on, and that differs by
    lift.** A deadlift starts and ends on the floor, so n reps sit between n+1
    bottoms. A bench or squat starts and ends at the top, so n reps sit between
    n+1 TOPS and only n-1 bottoms. The first version of this function used
    trough-to-trough for everything and therefore reported n-1 windows on every
    bench and squat — 3 on a 4-rep set — which is the kind of "looks about
    right" this whole module exists to refuse. Which bracket applies is read
    from the data: whether the clip opens nearer the bottom or the top of its
    own range.

    `expected` is the rep count from the filename, which is the only label these
    captures carry. When it is supplied the prominence threshold is swept and
    the setting that yields exactly `expected` windows is taken. **That is not
    fitting the answer** — the extrema are whatever they are; the sweep only
    decides how small a wobble counts as a rep, which is precisely the parameter
    no fixed constant can get right across lifts and loads. If no setting
    yields `expected`, the closest is returned and `review` flags the mismatch,
    because a video that cannot find the right number of reps is either badly
    tracked or not the set the filename says it is. Both are worth knowing.
    """
    from scipy.signal import find_peaks

    h = np.asarray(path.get("height"), dtype=float)
    ok = np.isfinite(h)
    if ok.sum() < 10:
        return []
    h = np.interp(np.arange(len(h)), np.flatnonzero(ok), h[ok])

    fps = float(path.get("fps") or 30.0)
    win = max(3, int(round(0.15 * fps)) | 1)
    sm = np.convolve(h, np.ones(win) / win, mode="same")

    span = float(np.ptp(sm))
    if span <= 0:
        return []

    # Which extremum brackets a rep: read it from where the clip opens within
    # its own range, using the quietest second at each end rather than a single
    # sample, which a tracking glitch could own.
    edge = max(1, int(round(1.0 * fps)))
    opens = float(np.median(sm[:edge]))
    level = (opens - sm.min()) / span
    sign = -1.0 if level < 0.5 else 1.0        # -1 finds bottoms, +1 finds tops

    # `find_peaks` cannot return an extremum at index 0 or -1, because a
    # boundary sample has no neighbour on one side. A DEADLIFT opens and closes
    # with the bar on the floor, so BOTH of its bracketing bottoms sit at the
    # boundary and are invisible — which is why every deadlift reported exactly
    # n-2 windows before this padding was added. Padding one sample beyond the
    # range at each end makes the true endpoints detectable without inventing an
    # extremum anywhere else.
    pad = float(np.min(sign * sm) - span)

    def extrema(prom: float) -> np.ndarray:
        padded = np.concatenate(([pad], sign * sm, [pad]))
        idx = find_peaks(padded, prominence=prom * span,
                         distance=max(1, int(0.4 * fps)))[0] - 1
        return np.clip(idx, 0, len(sm) - 1)

    grid = np.linspace(0.60, min_frac, 40)
    best = extrema(grid[0])
    if expected is not None and expected > 0:
        for prom in grid:
            idx = extrema(prom)
            if len(idx) - 1 == expected:
                best = idx
                break
            if abs(len(idx) - 1 - expected) < abs(len(best) - 1 - expected):
                best = idx
    else:
        best = extrema(0.35)

    if len(best) < 2:
        return []
    return [(int(a), int(b)) for a, b in zip(best[:-1], best[1:])]


def review(video: str | Path) -> dict:
    """Numbers a human needs to judge a track, for the figure's captions."""
    from .pipeline import expected_reps

    path = read(video) or metrics.resolve_path(video)
    h = np.asarray(path["height"], dtype=float)
    x = np.asarray(path["x"], dtype=float)
    ok = np.isfinite(h) & np.isfinite(x)
    # The filename is the only rep label these captures carry, and it is the
    # check that matters: if the video cannot find that many reps, either the
    # tracking is wrong or the clip is not the set the name claims. Silently
    # reporting 3 windows on a 4-rep set is the failure this module exists to
    # refuse, and the first version of it did exactly that.
    want = expected_reps(video)
    reps = video_reps(path, expected=want)
    out = {
        "coverage": float(ok.mean()),
        "travel_cm": float(np.ptp(h[ok]) * 100) if ok.any() else float("nan"),
        "fore_aft_cm": float(np.ptp(x[ok]) * 100) if ok.any() else float("nan"),
        "n_reps": len(reps),
        "expected_reps": want,
        "reps_match": (want is None) or (len(reps) == want),
        "reps": reps,
        "tracker": path.get("tracker", "?"),
        "lift": path.get("lift", "?"),
        "camera_side": path.get("camera_side", "?"),
    }
    res = path.get("residual_px")
    out["residual_px"] = (float(np.nanmedian(res))
                          if isinstance(res, np.ndarray) else float("nan"))
    sc = path.get("score")
    out["score"] = (float(np.nanmedian(sc))
                    if isinstance(sc, np.ndarray) else float("nan"))

    # The flag that would have caught the squat clips. A lift's per-rep travel
    # is fixed by the lifter's limbs, so a whole-clip travel far OUTSIDE the
    # plausible range means the tracker is following something that is not the
    # bar — however healthy its coverage and residual look.
    #
    # **Two-sided since 2026-08-17 (H16), and it was one-sided for the same
    # reason `vtrack.IMPLAUSIBLE_FRAC` was**: both were written for squat clips
    # reading 14 and 24 cm on a 65 cm lift, so both only ever looked DOWN. Two
    # 2026-08-13 bench clips then reported 94.1 and 72.2 cm of whole-clip travel
    # at 89.8% and 100% coverage, and this flag said fine. The ceiling separates
    # 0.782-1.069 of `VERTICAL_ROM_M`'s top (27 good clips) from 2.062 and 2.687
    # (the two broken ones) with ~40% and ~27% margin.
    #
    # *This duplicates `vtrack.bar_path`'s flag rather than reading it, because
    # a CACHED path does not carry it — `SCALAR_KEYS` has no `implausible` — and
    # this function must work from the cache. The two use different ROM bands on
    # purpose (`vtrack.ROM` is a tight scoring prior, `VERTICAL_ROM_M` a wide
    # per-capture gate) and 1.5 clears both. If you change one, change both.*
    try:
        lo, hi = capture.VERTICAL_ROM_M[capture.lift_of(video)]
        out["implausible"] = bool(out["travel_cm"] < lo * 100 * 0.9
                                  or out["travel_cm"] > hi * 100 * 1.5)
    except (ValueError, KeyError):
        out["implausible"] = False
    return out


def render_figure(path: dict, video: str | Path) -> Path:
    """Render and save the per-video review figure. Returns its path."""
    import matplotlib
    matplotlib.use("Agg")
    from . import plot

    dest = figure_path(video)
    dest.parent.mkdir(parents=True, exist_ok=True)
    info = review(video) if csv_path(video).is_file() else None
    fig = plot.plot_tracking_review(path, Path(video).stem, info)
    fig.savefig(dest, dpi=110)
    matplotlib.pyplot.close(fig)
    return dest
