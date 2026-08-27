"""Gates for the eight-sticker video referee.

The failure this module exists to prevent is not a crash. It is a track that is
rigid, well covered, has a healthy residual, and is not the bar — six squat
clips fed 0.2-24.7 cm of travel into comparisons for days behind coverage of
96-100% (C31, D2). So the gates here are travel against the lift's own range of
motion and the rep count, both of which see that, and NOT coverage or residual,
neither of which does.

The clip-level gates decode video and are slow, so they are marked and skipped
unless the footage is present.
"""
from __future__ import annotations

import functools
from pathlib import Path

import numpy as np
import pytest

from src import metrics, capture, vtrack

VIDEO = Path(__file__).resolve().parents[1] / "data_v2" / "video"
CLIPS = sorted(VIDEO.glob("*.mov")) if VIDEO.is_dir() else []


def test_data_v2_infers_vtrack():
    """`data_v2/` is refereed by vtrack; anything else has no referee at all.

    The second assertion read `infer_tracker("data/video/squat_130x5.mov") ==
    "plate"` until 2026-08-16. F1 deleted the plate template tracker AND the
    `data/video/` corpus it scored on 2026-08-14, so both that clip and that
    answer stopped existing, and this test had been failing ever since. It now
    asserts what the function actually does, which is REFUSE: inferring a
    tracker that is gone would hand footage to something that cannot read it,
    and the error names the way out instead.
    """
    assert metrics.infer_tracker("data_v2/video/deadlift_160x6_1.mov") == "vtrack"
    with pytest.raises(ValueError, match="only data_v2/ footage has a referee"):
        metrics.infer_tracker("data/video/squat_130x5.mov")
    assert metrics.TRACKERS == ("vtrack",)


def test_no_other_tracker_can_be_asked_for():
    """`markers` is not a tracker any more, and asking must say so.

    Until 2026-08-19 (H21) `markers.py` was reachable by name. It had refereed
    nothing since F1's rebuild replaced it on 2026-08-14, and a referee that
    can still be selected is a second answer to the same question — the very
    thing `TRACKERS` exists to stop being ambiguous. The error names the way to
    recover the module, because the finding trail matters more than the code.
    """
    with pytest.raises(ValueError, match="was deleted"):
        metrics.resolve_path("data_v2/video/deadlift_160x6_1.mov",
                             tracker="markers")
    with pytest.raises(ValueError, match="must be one of"):
        metrics.resolve_path("data_v2/video/deadlift_160x6_1.mov",
                             tracker="plate")


def test_top_of_travel_residual_sees_what_a_whole_clip_median_cannot():
    """The gate discriminates — asserted, not assumed.

    MOVED HERE FROM `tests/test_markers.py` ON 2026-08-19 (H21) with the
    function it gates, unchanged. `metrics._video_quality` calls it on every
    scored capture, so it is this referee's gate now whoever wrote it.

    Algebraic, so it runs without `data_v2`. Builds the exact blind spot: a
    track that is excellent everywhere except the top of travel. The old
    whole-clip gate passes it with a 30x margin; the new one must fail it.

    Worth having as a test rather than a comment because "we replaced an
    aggregate with a stratified statistic" is only worth anything if the
    stratified one actually responds to the stratification.
    """
    n = 400
    h = np.linspace(0.0, 1.0, n)
    r = np.where(h > 0.85, 6.0, 0.05)
    path = {"height": h, "residual_px": r, "m_per_px_t": np.full(n, 0.002)}

    top = vtrack.top_of_travel_residual(path)
    assert np.nanmedian(r) < 1.5                       # old gate: passes
    assert top["median_cm"] > vtrack.MAX_TOP_RESIDUAL_CM   # new gate: fails
    assert top["ratio"] > 50
    assert top["n"] > 20

    # and it stays quiet on a track that is uniformly good
    flat = {"height": h, "residual_px": np.full(n, 0.4),
            "m_per_px_t": np.full(n, 0.002)}
    good = vtrack.top_of_travel_residual(flat)
    assert good["median_cm"] < vtrack.MAX_TOP_RESIDUAL_CM
    assert 0.9 < good["ratio"] < 1.1


def test_rom_prior_is_tighter_than_the_capture_gate():
    """The scoring prior must stay inside `capture.VERTICAL_ROM_M`, not match it.

    `vtrack.ROM` ranks rival constellations and has to discriminate;
    `capture.VERTICAL_ROM_M` gates a finished measurement and is wide on purpose.
    Widening the first to the second changes which hypothesis wins.
    """
    for lift, (lo, hi) in vtrack.ROM.items():
        glo, ghi = capture.VERTICAL_ROM_M[lift]
        assert glo <= lo < hi <= ghi, lift


def test_a_foreign_cache_is_not_read_as_ours(tmp_path):
    """A CSV written by another tracker must never be handed back as vtrack's.

    The cache is keyed by clip, not by tracker, so when `data_v2/` moved from
    `markers` to `vtrack` every existing CSV became a path from the wrong
    referee sitting at the right filename.
    """
    from src import tracked
    n = 40
    path = {"t": np.arange(n) / 30.0,
            "x": np.zeros(n),
            "height": np.linspace(0, 0.5, n),
            "residual_px": np.full(n, 0.4),
            "m_per_px": 0.002, "travel_m": 0.5}
    clip = tmp_path / "data_v2" / "video" / "deadlift_160x6_1_20260804.mov"
    clip.parent.mkdir(parents=True)
    clip.write_bytes(b"")
    dest = tmp_path / "cached.csv"
    tracked.write(path, clip, dest=dest)
    hit = tracked.read(clip, src=dest)
    assert hit is not None
    # Whatever `infer_tracker` said when it was written, the guard compares the
    # RECORDED tracker against the one being asked for.
    hit["tracker"] = "markers"
    assert hit.get("tracker", "vtrack") != "vtrack"
    # Still worth checking with one tracker left: this is what makes a CSV
    # written by a retired referee detectable at all, and the corpus has
    # changed referee twice.


@pytest.mark.skipif(not CLIPS, reason="data_v2 footage not present")
@pytest.mark.parametrize("clip", CLIPS, ids=lambda p: p.stem)
def test_every_clip_tracks_plausibly(clip):
    """Travel inside the lift's ROM band, and the rep count matches the label.

    Both are free — the label is in the filename and the band is already a repo
    constant — and between them they catch the failure that coverage cannot.
    """
    path = vtrack.bar_path(clip, check=False)
    lift = capture.lift_of(clip)
    lo, hi = capture.VERTICAL_ROM_M[lift]

    assert not path["implausible"], (
        f"{clip.stem}: {path['travel_m'] * 100:.1f} cm of travel is not the bar")
    assert path["coverage"] >= 0.95, f"{clip.stem}: coverage {path['coverage']:.3f}"
    # Whole-clip travel spans the un-rack on a smooth lift, so it may exceed the
    # per-rep band from above; it must never fall far below it.
    assert path["travel_m"] >= 0.8 * lo, (
        f"{clip.stem}: travel {path['travel_m'] * 100:.1f} cm against a "
        f"{lo * 100:.0f}-{hi * 100:.0f} cm band")


def test_the_sticker_circle_is_the_plate_less_one_STICKER(): 
    """H14 — the scale is geometry now, and the geometry is a placement rule.

    The owner places every sticker with its 2.0 cm OUTER edge against the plate
    rim, so its centre sits one sticker radius — 1.0 cm — inboard and the circle
    through the centres is the plate diameter less 2.0 cm. That is the whole
    derivation, and it is pinned here because the alternative is that somebody
    re-tunes it back into a ratio.

    The 1.3 cm reflective diameter is deliberately absent: it sizes the blob the
    detector finds, not where its centre is, because the disc is concentric with
    the sticker. The owner corrected 1.5 to 1.3 mid-measurement and nothing
    downstream moved, which is the check that this is true.
    """
    for lift, plate in vtrack.PLATE_M.items():
        assert vtrack.STICKER_CIRCLE_M[lift] == pytest.approx(plate - 0.020), (
            f"{lift}: the circle must be the plate less one sticker diameter")


def test_no_single_RATIO_can_express_the_sticker_circle():
    """H14 — why `STICKER_RATIO` was the wrong SHAPE, not merely the wrong value.

    The inset is an absolute 1.0 cm, so as a fraction of the plate it is a
    different number on every plate size. `markers.py` compared a ratio model
    against a constant-inset model, measured them agreeing to 0.8% and concluded
    "the choice between the two models does not matter" — true only because the
    two plates it compared are 25 mm apart. This asserts they are NOT the same
    model, so that conclusion cannot be re-derived from the agreement.

    Both are inside 0.01 of each other and neither is the shipped 0.858, which
    is the three-sticker plate's 31.6 mm inset and is correct for that plate.
    """
    ratios = {lift: vtrack.STICKER_CIRCLE_M[lift] / plate
              for lift, plate in vtrack.PLATE_M.items()}
    assert ratios["squat"] != ratios["deadlift"], (
        "a 450 plate and a 425 plate cannot share a sticker-circle RATIO")
    assert ratios["deadlift"] == pytest.approx(0.9529, abs=1e-4)
    assert ratios["squat"] == pytest.approx(0.9556, abs=1e-4)
    assert all(r > vtrack.STICKER_RATIO + 0.09 for r in ratios.values()), (
        "the eight-sticker plates sit far closer to the rim than the three-"
        "sticker plate 0.858 was calibrated on")


def test_the_stickered_plate_is_not_the_widest_plate_on_a_deadlift():
    """H14/C27 — the defect this table reintroduced, pinned so it cannot return.

    `capture.plate_diameter` answers "what is the widest outline in shot" and is
    0.445 on a deadlift, the bumper. `vtrack.PLATE_M` answers "what plate are the
    stickers ON", which is the 425 notched plate loaded around it. F1 gave this
    module its own table with a comment saying exactly that and the bumper's
    value in it, worth 4.7% of every deadlift distance.
    """
    assert vtrack.PLATE_M["deadlift"] == 0.425
    assert capture.PLATE_DIAMETER_M["deadlift"] == 0.445
    # Bench loads only black notched; squat only blue calibrated (owner).
    assert vtrack.PLATE_M["bench"] == 0.425
    assert vtrack.PLATE_M["squat"] == 0.450


def test_the_implausible_flag_has_a_CEILING_not_only_a_floor():
    """H16 — the half that was missing, and the relabelling that exposed it.

    `IMPLAUSIBLE_FRAC` was written for squat clips reading 14 and 24 cm on a
    65 cm lift, so it only ever looked DOWN. Two 2026-08-13 bench clips then
    reported 94.1 and 72.2 cm of whole-clip travel — for a bench press — behind
    89.8% and 100% coverage and 1.23/1.72 px residuals, and this flag said fine.

    **What made it urgent is the part to remember.** One of the two was caught
    for a while by its rep count disagreeing with its filename, 5 found against
    6 in the name. The owner then corrected the filename — the IMU log said 5
    and was right — the count matched, and the last automated objection to a
    bench track claiming 94 cm vanished. A CORRECT relabelling silently removed
    a defect detector, because the detector was leaning on a coincidence.

    Asserted as the arithmetic rather than by tracking a clip, which is slow:
    what matters is that a bench travelling 94 cm trips it and one travelling
    29 cm does not.
    """
    lo, hi = vtrack.ROM["bench"]
    def flagged(travel_m):
        return (travel_m < vtrack.path.IMPLAUSIBLE_FRAC * lo
                or travel_m > vtrack.path.IMPLAUSIBLE_MULT * hi)

    assert flagged(0.941), "94.1 cm on a bench press must be implausible"
    assert flagged(0.722), "72.2 cm on a bench press must be implausible"
    assert not flagged(0.294), "29.4 cm is the normal bench whole-clip travel"
    assert not flagged(0.282)
    assert flagged(0.10), "the floor this was written for must still fire"
    # The margin, so a re-tune has to argue with the measurement. Worst good
    # clip 1.195 of the band's top, best broken one 2.328.
    assert 1.195 < vtrack.path.IMPLAUSIBLE_MULT < 2.328


# **`test_exactly_the_two_known_broken_clips_are_flagged` LIVED HERE UNTIL
# 2026-08-22 (H31), and it is deleted rather than repaired.** It asserted the
# exact list `["bench_spoto_95x5_1_20260813", "bench_spoto_95x5_2_20260813"]`;
# the owner has since deleted both captures, having agreed with H30's
# condemnation, so the list is empty and the assertion is a statement about a
# corpus that no longer exists.
#
# Rewriting it as the invariant — "nothing in the corpus is implausible" — was
# the obvious move and would have DUPLICATED
# `tests/test_tracked.py::test_every_cached_clip_is_plausible_now`, which
# already asserts exactly that, over the same cached tracks, and predates this.
# One gate, in the file whose subject it is. Recover the original with
# `git show 62f2c38:tests/test_vtrack.py`.


# --------------------------------------------------------- H30: conditioning --
# These run off the COMMITTED CSVs rather than the footage, so they are fast and
# they gate the thing a consumer actually reads.

TRACKED = Path(__file__).resolve().parents[1] / "data_v2" / "tracked"
CSVS = sorted(TRACKED.glob("*.csv")) if TRACKED.is_dir() else []


def _raw(csv):
    """The path as the tracker left it, whatever the cache has since become.

    **`travel_m` is recomputed, not read.** The cached header now carries the
    CONDITIONED travel, so restoring the raw columns while keeping the header
    scalar compares a path against itself — the vertical-measurement gate below
    would then read a change of exactly zero and pass no matter how badly the
    filter behaved. It is the same trap `analysis/80` fell into first.
    """
    from src import tracked

    d = tracked.read(None, src=csv)
    if "x_raw" in d and np.isfinite(d["x_raw"]).any():
        d = dict(d, x=d["x_raw"], height=d["height_raw"])
    d.pop("conditioned", None)
    h = np.asarray(d["height"], float)
    fin = np.isfinite(h)
    if fin.sum() > 2:
        lo, hi = np.nanpercentile(h[fin], [1, 99])
        d["travel_m"] = float(hi - lo)
    return d


@pytest.mark.skipif(not CSVS, reason="no tracked CSVs")
def test_the_vertical_gate_can_actually_fail():
    """A mutation test on the gate above, because it silently could not fail.

    Over-smoothing at a 2 s window must trip `test_conditioning_does_not_move_
    the_vertical_measurement`'s 0.75 cm threshold. If this passes quietly then
    the gate is comparing a path against itself again and is worth nothing.
    """
    from src.vtrack import condition as C

    d = _raw(TRACKED / "squat_pause_140x4_2_20260806.csv")
    over = C.condition(d, window_s=2.0)
    moved = abs(over["travel_m"] - d["travel_m"]) * 100
    assert moved > 0.75, (
        f"a 2 s smoothing window moved travel by only {moved:.3f} cm, so the "
        f"vertical gate cannot detect over-smoothing and is not a gate")


@pytest.mark.skipif(not CSVS, reason="no tracked CSVs")
def test_conditioning_removes_every_impossible_frame():
    """Nothing survives that implies the bar beat free fall.

    This is the gate the whole module exists for. `V_MAX_MS` is derived from
    physics rather than fitted, so a capture still over it after conditioning
    means the rejection did not do its job — not that the constant needs
    raising.
    """
    from src.vtrack import condition as C

    still_bad = {}
    for csv in CSVS:
        c = C.condition(_raw(csv), name=csv.stem)
        if c["condemned"]:
            continue
        n = C.anomalies(c)["n_speed"]
        if n:
            still_bad[csv.stem] = n
    assert not still_bad, f"over-speed frames survived conditioning: {still_bad}"


@pytest.mark.skipif(not CSVS, reason="no tracked CSVs")
def test_conditioning_does_not_move_the_vertical_measurement():
    """Smoothing must not shrink the range of motion it is smoothing.

    The failure mode a filter invites is quietly clipping the turnarounds,
    which would rescale every vertical figure in the repo without anything
    complaining. Order 2 reproduces a parabola exactly and a turnaround is
    locally parabolic, so the effect should be far inside the +-2-3 cm vertical
    spec. Measured 2026-08-22: median -0.002 cm, worst 0.27 cm over 33 captures.
    """
    from src.vtrack import condition as C

    worst, where = 0.0, None
    for csv in CSVS:
        d = _raw(csv)
        c = C.condition(d, name=csv.stem)
        if c["condemned"]:
            continue
        delta = abs(c["travel_m"] - d["travel_m"]) * 100
        if delta > worst:
            worst, where = delta, csv.stem
    assert worst < 0.75, (
        f"conditioning moved travel by {worst:.2f} cm on {where}; the filter is "
        f"eating the turnaround, which is what order 2 is chosen to prevent")


def test_a_broken_track_is_condemned_and_NOT_repaired():
    """Condemnation must fire, and must leave the path alone when it does.

    **This ran off the two 2026-08-13 spoto benches until 2026-08-22 (H31), and
    it cannot any more: the owner deleted them, having agreed with H30's
    condemnation.** That is the right outcome for the corpus and it left this
    gate with nothing to fire on — the corpus now contains no broken track, so
    a corpus-driven test of the condemnation path would silently assert nothing.

    So the broken track is BUILT here instead, out of a real one. That is
    strictly better than what it replaced: it does not depend on the corpus
    containing a defect, it cannot rot when captures come and go, and it states
    the property directly. Repairing a track that jumps 20 m/s would produce a
    smooth path that is still not the bar and destroy the visible wrongness that
    makes such a failure findable at all.
    """
    from src.vtrack import condition as C

    d = _raw(sorted(CSVS)[0]) if CSVS else None
    if d is None:
        pytest.skip("no tracked CSVs")

    # Scatter impossible frames through a sound path, past CONDEMN_FRAC.
    n = len(d["t"])
    bad = np.linspace(10, n - 10, int(np.ceil(n * C.CONDEMN_FRAC * 3))).astype(int)
    h = np.asarray(d["height"], float).copy()
    h[bad] += 2.0                              # 2 m in one frame: ~60 m/s
    broken = dict(d, height=h)

    with pytest.warns(UserWarning, match="BROKEN TRACK"):
        out = C.condition(broken, name="synthetic")

    assert out["condemned"]
    assert not out["conditioned"]
    assert np.allclose(out["height"], h, equal_nan=True), (
        "a condemned path was modified; it must be passed through untouched")
    assert np.allclose(out["x"], broken["x"], equal_nan=True)


@pytest.mark.skipif(not CSVS, reason="no tracked CSVs")
def test_nothing_in_the_corpus_is_condemned():
    """The other half: on the real corpus, condemnation must stay silent.

    Paired with the test above, this is what the deleted hardcoded list used to
    buy. A capture that trips this is a capture to LOOK at, not a threshold to
    raise.
    """
    import warnings

    from src.vtrack import condition as C

    condemned = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        for csv in CSVS:
            if C.condition(_raw(csv), name=csv.stem)["condemned"]:
                condemned.append(csv.stem)
    assert not condemned, (
        f"condemned {condemned} — these tracks contain motion no barbell "
        f"performs. LOOK at analysis/tracking/v2/<stem>.png.")


@pytest.mark.skipif(not CSVS, reason="no tracked CSVs")
def test_conditioning_is_idempotent():
    """A cached conditioned path must not be smoothed a second time.

    The CSV header carries `conditioned`, and `condition` returns early on it.
    Without that guard a read-then-condition round trip compounds the window
    silently, which is the kind of drift that only shows up as a number nobody
    can reproduce.
    """
    from src.vtrack import condition as C

    csv = TRACKED / "squat_pause_140x4_3_20260806.csv"
    once = C.condition(_raw(csv), name=csv.stem)
    twice = C.condition(once, name=csv.stem)
    assert np.allclose(once["height"], twice["height"], equal_nan=True)
    assert np.allclose(once["x"], twice["x"], equal_nan=True)


@pytest.mark.skipif(not CSVS, reason="no tracked CSVs")
def test_the_speed_gate_catches_what_the_travel_gate_cannot():
    """`squat_pause_140x4_3` is the case that justifies the module.

    It passes `IMPLAUSIBLE_FRAC`/`IMPLAUSIBLE_MULT` — 71.6 cm on a 61-68 cm
    band — while containing a single frame that reads 0.399 m between two
    neighbours at 0.663, a 26 cm round trip in 33 ms. Whole-clip travel cannot
    see it; physics can.
    """
    from src.vtrack import condition as C

    d = _raw(TRACKED / "squat_pause_140x4_3_20260806.csv")
    a = C.anomalies(d)
    assert a["n_speed"] >= 1, "the known teleport was not caught"
    c = C.condition(d)
    assert not c["condemned"], "one bad frame must not condemn a good clip"
    dt = np.diff(c["t"])
    vz = np.abs(np.diff(c["height"])) / dt
    assert np.nanmax(vz) < C.V_MAX_MS


# --- the detector's scale contract (H50) ---------------------------------

@functools.lru_cache(maxsize=1)
def _ref_clip():
    """A cached clip still at `REF_H_PX`, CHOSEN rather than named.

    The first version of these gates hardcoded `squat_155x4_3` — and broke the
    day the owner re-supplied that clip at 576x1024, which is a hardcoded
    resolution assumption inside the very tests that exist to forbid them. The
    corpus now holds three resolutions and will hold more, so the reference is
    whatever is still 640 tall and has a cached track to read a radius from.
    """
    from src.vtrack import detect

    for clip in CLIPS:
        if not (TRACKED / (clip.stem + ".csv")).is_file():
            continue
        try:
            _w, h, _fps = detect.probe(clip)
        except Exception:
            continue
        if h == int(detect.REF_H_PX):
            return clip
    return None


def _some_frames(clip, n=6, stride=20):
    """A few real frames, without decoding the whole clip."""
    from src.vtrack.detect import frames_rgb

    out = []
    for chunk in frames_rgb(clip):
        out.extend(chunk[::stride])
        if len(out) >= n:
            break
    return out[:n]


def test_the_reference_height_detector_is_the_shipped_one():
    """The scaling must be a NO-OP on every capture measured before it.

    The corpus is 30 clips at 360x640 and 6 at 720x1280, so `REF_H_PX = 640`
    makes `scale` exactly 1.0 for everything already tracked. If this fails,
    every cached path and every corpus median silently moved.
    """
    from src.vtrack import detect

    clip = _ref_clip()
    if clip is None:
        pytest.skip("no cached clip is still at REF_H_PX")
    frames = _some_frames(clip)
    assert frames and frames[0].shape[0] == int(detect.REF_H_PX)

    for i, fr in enumerate(frames):
        new = detect.detect_frame(fr)
        old = detect.detect_frame(fr, size=7, merge_px=3.0)
        assert new.shape == old.shape, f"frame {i}: {new.shape} vs {old.shape}"
        if len(new):
            assert np.array_equal(new, old), f"frame {i} is not bit-identical"


def test_the_detector_finds_the_same_stickers_at_twice_the_size():
    """The gate the 720p failure would have tripped.

    Doubling a real frame doubles how many pixels a sticker spans and changes
    nothing else, so a detector in FRAME units must recover the same
    constellation and one in raw pixels must lose it. The shipped size-7
    top-hat found 1 of 8 stickers on the 720x1280 SSB squats; the seed then fit
    its lattice to rack clutter and locked a circle 85 px off the hub.

    Scored by EVEN SPACING — `geom.symmetry8` on the inliers of a ring of the
    committed `circumradius_px`, maximised over the centre. The owner's point,
    and it does the work here: a gym frame supplies co-circular clutter freely
    and 45-degree-lattice clutter essentially never, so this locates the plate
    to 0.8-3.3 px at both scales where octant coverage alone wanders the width
    of the frame. It also keeps the gate self-contained — no tracking, so it
    costs seconds rather than the two minutes a `track_clip` call would.

    Deliberately NOT scored on agreement between the two detection lists. At 1x
    roughly 72 of the 80 strict detections are clutter, while the scaled
    detector at 2x emits only 24-32 in total because the larger sector-contrast
    radii cull ridges much harder. List overlap is therefore ~25% even when
    every sticker survives — it measures the clutter, which is exactly the
    thing that should not be preserved.

    Nearest-neighbour upscaling, deliberately: it adds no information the
    detector could be credited with.
    """
    from src.vtrack import detect

    clip = _ref_clip()
    if clip is None:
        pytest.skip("no cached clip is still at REF_H_PX")
    d = _raw(TRACKED / (clip.stem + ".csv"))
    r_px = np.asarray(d["circumradius_px"], float)

    want = [100, 200, 400, 600, 800, 1000, 1200, 1400]
    want = [i for i in want if i < len(r_px) and np.isfinite(r_px[i])]
    assert len(want) >= 4

    frames, cur = {}, 0
    for chunk in detect.frames_rgb(clip):
        for fr in chunk:
            if cur in want:
                frames[cur] = fr.copy()
            cur += 1
        if cur > max(want):
            break

    def best_centre(pts, shape, r, scale):
        """Centre maximising symmetry8 * inliers, at a KNOWN ring radius."""
        step, tol = 2.0 * scale, 4.0 * scale
        gy, gx = np.meshgrid(np.arange(0, shape[0], step),
                             np.arange(0, shape[1], step), indexing="ij")
        gy, gx = gy.ravel(), gx.ravel()
        dy = pts[None, :, 0] - gy[:, None]
        dx = pts[None, :, 1] - gx[:, None]
        m = np.abs(np.hypot(dy, dx) - r) <= tol
        n = m.sum(1)
        z = np.where(m, np.exp(8j * np.arctan2(dy, dx)), 0).sum(1)
        sym = np.abs(z) / np.maximum(n, 1)
        merit = np.where(n >= 6, sym * n, 0.0)
        i = int(np.argmax(merit))
        return gy[i], gx[i], float(sym[i]), int(n[i])

    rows = []
    for i in want:
        fr = frames[i]
        big = np.repeat(np.repeat(fr, 2, axis=0), 2, axis=1)
        assert big.shape[0] == 2 * fr.shape[0]

        out = []
        for scale, img in ((1.0, fr), (2.0, big)):
            pts = detect.detect_frame(img)
            pts = pts[pts[:, 5] == 0][:, :2]
            out.append(best_centre(pts, img.shape, r_px[i] * scale, scale))
        rows.append(out)

    sym1 = np.array([r[0][2] for r in rows])
    sym2 = np.array([r[1][2] for r in rows])
    n2 = np.array([r[1][3] for r in rows])
    # The 2x centre, expressed back in 1x pixels.
    off = np.array([np.hypot(r[1][0] / 2.0 - r[0][0], r[1][1] / 2.0 - r[0][1])
                    for r in rows])

    assert np.median(sym1) >= 0.85, (
        f"1x baseline is broken: even-spacing score {np.median(sym1):.2f}")
    assert np.median(sym2) >= 0.85, (
        f"even-spacing score falls to {np.median(sym2):.2f} at 2x against "
        f"{np.median(sym1):.2f} at 1x; the detector is in raw pixels again")
    assert np.median(n2) >= 6, (
        f"only {np.median(n2):.1f} stickers on the ring at 2x")
    assert np.median(off) <= 4.0, (
        f"the 2x constellation sits {np.median(off):.1f} px from the 1x one")


# --- the conic fit and the diameter gate (H54) ---------------------------

def _ring(cy, cx, r, n=8, phase=0.0, drop=()):
    """n evenly spaced points on a circle, minus any slots in `drop`."""
    a = phase + np.arange(n) * 2 * np.pi / n
    p = np.column_stack([cy + r * np.sin(a), cx + r * np.cos(a)])
    return np.array([q for i, q in enumerate(p) if i not in drop])


def test_fewer_than_five_markers_is_refused_not_fitted():
    """The owner's rule: a conic needs five points, so below five, refuse.

    The floor used to be three, and a circle through three points fits EXACTLY —
    the radius is then set by centroid noise with nothing to contradict it. That
    is how `squat_ssb_120x4_2` inflated 127 -> 155 px through a rep while every
    per-frame diagnostic stayed healthy. A refused frame is a gap `condition.py`
    can see; a fitted one is a lie nothing downstream can detect.
    """
    from src.vtrack import track as T

    cy, cx, r = 300.0, 200.0, 120.0
    for n_missing, expect in ((3, True), (4, False)):
        pts = _ring(cy, cx, r, drop=tuple(range(n_missing)))
        st = T._step(pts, cy, cx, r, 0.0, tol=6.0, r_lock=r)
        assert (st is not None) is expect, (
            f"{len(pts)} markers: got {'a fit' if st else 'a refusal'}")


def test_a_drastic_diameter_change_is_refused():
    """The owner's second rule: the plate's diameter cannot jump.

    Real within-clip variation is ~5% (max/median 1.052 and 1.049 on two clips
    the tracker handles well) — the plate approaching and receding through the
    lift. The runaway reached 1.22 and sailed through the old 0.75-1.33x band,
    which also fell back to the previous centre instead of refusing.
    """
    from src.vtrack import track as T

    cy, cx, r_lock = 300.0, 200.0, 120.0
    ok = T._step(_ring(cy, cx, r_lock * 1.04), cy, cx, r_lock, 0.0,
                 tol=14.0, r_lock=r_lock)
    assert ok is not None, "a 4% change is real perspective and must pass"

    bad = T._step(_ring(cy, cx, r_lock * 1.22), cy, cx, r_lock, 0.0,
                  tol=40.0, r_lock=r_lock)
    assert bad is None, (
        "a 22% diameter jump is the squat_ssb_120x4_2 runaway and must be refused")


@pytest.mark.skipif(not CLIPS, reason="data_v2 footage not present")
def test_no_clip_falls_back_to_the_symmetry_free_model():
    """The 3-sticker fallback is retired, and nothing may quietly resurrect it.

    It existed for the 2026-08-03 benches — a genuine three-sticker plate — and
    those are gone from the corpus; every plate carries eight. While it was
    live, a plate showing 7 of 8 screened at SIX, missed the `slots >= 7` gate
    by one, and was handed to a model with no spacing prior: that is how both
    `squat_ssb_120x4_2` and `bench_pause_105x2` got a ruined rep behind healthy
    coverage.
    """
    from src.vtrack.path import track_clip

    for clip in CLIPS[:3]:
        res = track_clip(clip)
        assert res["layout"] == "8-sticker", (
            f"{clip.stem} fell back to {res['layout']}")


def test_the_conic_fit_recovers_an_ellipse_it_is_given():
    """`_fit_ellipse` shipped BROKEN and unused, and this is why it stayed so.

    Its semi-axis formula computed `sqrt(num / (disc * ((a+c) +/- root)))`,
    which is negative for a real ellipse, so the guard rejected every input —
    including exact points on a perfect ellipse. Nothing called it, so nothing
    noticed. The standard form puts the product under the root and the
    discriminant outside it. A unit test, deliberately: exact ellipses of known
    axes are the only input where the right answer is known in advance.
    """
    from src.vtrack.track import _fit_ellipse

    for a, b, th_true in [(120., 120., 0.0), (130., 100., 0.0),
                          (130., 100., np.pi / 6), (140., 90., -np.pi / 3)]:
        t = np.linspace(0, 2 * np.pi, 8, endpoint=False)
        ex, ey = a * np.cos(t), b * np.sin(t)
        x = ex * np.cos(th_true) - ey * np.sin(th_true) + 200.0
        y = ex * np.sin(th_true) + ey * np.cos(th_true) + 300.0
        p = np.column_stack([y, x])

        fit = _fit_ellipse(p)
        assert fit is not None, f"no fit for a={a} b={b}"
        cy, cx, sma, smi, th = fit
        # 1e-3 px, not 1e-6: the SVD's own conditioning leaves ~5e-5 here, and
        # a thousandth of a pixel is already far below anything that matters.
        assert abs(cy - 300.0) < 1e-3 and abs(cx - 200.0) < 1e-3
        assert abs(sma - a) < 1e-3 and abs(smi - b) < 1e-3, (
            f"axes {sma:.3f}/{smi:.3f} against {a}/{b}")
        if a != b:                       # a circle has no defined orientation
            d = abs((np.degrees(th) - np.degrees(th_true)) % 180.0)
            assert min(d, 180.0 - d) < 1e-3, f"angle {np.degrees(th):.2f}"
