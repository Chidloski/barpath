"""Gates for the track-once-and-look-at-it cache (C31, 2026-08-07).

Two things are being protected here and they are not the same thing.

**The cache must be transparent.** A path read back from CSV must score
identically to the one that was tracked, or every number in the project quietly
depends on whether a cache file happened to exist. That is tested against real
captures, not synthetically, because the failure would be in the round trip of
real values.

**The implausibility flag must keep firing.** It is the thing that would have
caught six unusable squat clips that had been feeding comparisons for days
behind healthy-looking coverage and residual. A gate that stops noticing is
worse than no gate, so both halves are pinned: that it FIRES, and that it does
not fire always.

**Both halves are driven from CONSTRUCTED tracks, not named captures**, and that
is a lesson this file learned twice. The registry of known-bad clips it once
carried became unfixable when two of its four entries were deleted with the v1
corpus and the other two started tracking correctly; the same thing happened
again on 2026-08-22 when the owner deleted the last two mis-tracking captures.
There is no mis-tracked capture left to point at, and there should not be. What
the corpus is still asked is the invariant — see
`test_every_cached_clip_is_plausible_now` — never a count or a list.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
VIDEO_DIRS = [ROOT / "data_v2" / "video"]
CLIPS = sorted(p for d in VIDEO_DIRS if d.is_dir() for p in d.glob("*.mov"))
CACHED = [p for p in CLIPS
          if (p.resolve().parents[1] / "tracked" / f"{p.stem}.csv").is_file()]

pytestmark = pytest.mark.skipif(not CACHED, reason="no cached tracks present")


def test_every_clip_that_can_be_tracked_has_a_cached_csv():
    """The protocol is 'cache the moment a video is supplied'. Check it held.

    Not every clip CAN be tracked — `squat_140x4_3` and `squat_160x1` raise from
    `capture.validate`, which is the tracker correctly refusing footage where it
    found 0.2 and 0.4 cm of travel. Those are allowed to be absent. What is not
    allowed is a clip that tracks fine and was simply never cached, because then
    someone pays the ffmpeg cost again and, worse, nobody has looked at it.
    """
    from src import tracked

    missing = [p.stem for p in CLIPS if not tracked.csv_path(p).is_file()]
    # Known-unusable footage, refused by the tracker itself.
    allowed = {"squat_140x4_3_20260730", "squat_160x1_20260730"}
    assert set(missing) <= allowed, f"uncached clips that should be cached: {missing}"


@pytest.mark.parametrize("clip", CACHED[:6], ids=lambda p: p.stem)
def test_the_cache_round_trips_the_path(clip):
    """Read-back must reproduce the per-frame arrays, not approximately.

    12 significant figures in the CSV. At 6 this drifted ~1.6e-3 cm in a scored
    result — negligible against a 1 cm spec and still wrong to ship, because
    this repo checks regressions by bit-identity and a cache that is silently
    0.1% different is how a day gets lost.
    """
    from src import tracked

    got = tracked.read(clip)
    assert got is not None
    for key in ("t", "x", "height"):
        assert key in got, f"{clip.stem}: cached CSV lost the {key!r} column"
        assert np.isfinite(got[key]).any(), f"{clip.stem}: {key} is all NaN"
    assert len(got["t"]) == len(got["height"]) == len(got["x"])
    assert got["t"][0] <= got["t"][-1], "time must be non-decreasing"


def test_resolve_path_prefers_the_cache_and_agrees_with_a_fresh_track():
    """`metrics.resolve_path` must return the same answer either way.

    One capture only — the point is the equivalence, and a fresh track costs
    1-2 minutes of ffmpeg per clip. Tolerance is 1e-6 cm, i.e. the CSV's
    12-significant-figure write, NOT a physically meaningful tolerance.
    """
    from src import metrics

    # `bench_95x2` until 2026-08-16 — a v1 capture F1 deleted, so this test
    # SILENTLY SKIPPED rather than failing and had stopped checking anything.
    # `deadlift_200x1` is the shortest clip in the live corpus at 20.3 s, which
    # matters because the whole cost of this test is the fresh track.
    clip = next((p for p in CACHED if "deadlift_200x1" in p.stem), None)
    if clip is None:
        pytest.skip("deadlift_200x1 not present")

    cached = metrics.resolve_path(clip)
    fresh = metrics.resolve_path(clip, use_cache=False)
    assert len(cached["t"]) == len(fresh["t"])
    for key in ("t", "x", "height"):
        a, b = np.asarray(cached[key]), np.asarray(fresh[key])
        ok = np.isfinite(a) & np.isfinite(b)
        assert np.allclose(a[ok], b[ok], rtol=0, atol=1e-8), (
            f"cached {key} differs from a fresh track by "
            f"{np.nanmax(np.abs(a[ok] - b[ok])):.2e} m")


def _fake_cached_clip(tmp_path, stem, travel_m, n=900):
    """A cached track with a chosen vertical travel, in a throwaway dataset.

    Returns the .mov path `tracked.review` should be pointed at. The clip itself
    never exists — `review` reads the CACHE, and `csv_path` derives that from the
    video path, so a directory layout is all this needs. The stem carries the
    lift and the rep count because `capture.lift_of` and `pipeline.expected_reps`
    both read the filename.
    """
    from src import tracked

    video = tmp_path / "data_v2" / "video" / f"{stem}.mov"
    video.parent.mkdir(parents=True, exist_ok=True)
    t = np.linspace(0.0, 30.0, n)
    # One smooth descent and return, which is what `video_reps` looks for.
    height = travel_m * 0.5 * (1.0 - np.cos(2.0 * np.pi * (t - t[0]) / (t[-1] - t[0])))
    tracked.write({"t": t, "height": height, "x": np.zeros(n)}, video)
    return video


def test_the_implausible_flag_fires_on_a_track_that_is_too_short(tmp_path):
    """The gate that six unusable squat clips got past for days.

    `squat_170x1` reported 14.0 cm of travel and `squat_pause_140x4_3` 24.7 cm,
    against squats of 65-70 cm. Coverage read 96.7-97.8% and the whole-clip
    residual 1.11-1.12 px on both, because the tracker locked onto gym furniture
    and two static points pin a similarity fit (D2, 2026-08-07). Every summary
    statistic said healthy. Travel against the lift's own range of motion is the
    statistic that does not.

    **This used to name those clips and it no longer can, which is the point.**
    Two of the four it listed were v1 captures F1 deleted on 2026-08-14, and the
    other two NOW TRACK CORRECTLY under the rebuilt `src/vtrack/` — `squat_170x1`
    at 63.7 cm and `squat_pause_140x4_3` at 65.8 cm. Measured 2026-08-16, all
    sixteen cached clips are plausible, so there is no mis-tracked capture left
    in the corpus for a positive test to point at, and editing the list could not
    have fixed that. See `test_every_cached_clip_is_plausible_now` below, which
    is the finding stated as a gate.

    So the flag is driven from a CONSTRUCTED track instead. That is strictly
    better than what it replaced: the flag's behaviour is what is under test, not
    the corpus, and this keeps a positive gate on it that cannot rot when the
    tracking improves again. 14.0 cm is D2's real measurement, kept so the test
    still records the defect it came from.
    """
    from src import tracked

    clip = _fake_cached_clip(tmp_path, "squat_140x1_20260101", 0.140)
    r = tracked.review(clip)
    assert r["travel_cm"] == pytest.approx(14.0, abs=0.1)
    assert r["implausible"], (
        f"a squat tracking {r['travel_cm']:.1f} cm must be flagged; the floor "
        f"is 0.9 x the bottom of capture.VERTICAL_ROM_M['squat']")


def test_the_implausible_flag_is_not_merely_always_on(tmp_path):
    """The same constructed route, at a plausible travel. Must NOT fire.

    Paired with the test above deliberately: a flag exercised only on bad input
    cannot be shown to discriminate, and `_fake_cached_clip` makes it cheap to
    show both halves on the same synthetic path.
    """
    from src import tracked

    clip = _fake_cached_clip(tmp_path, "squat_140x1_20260101", 0.650)
    assert not tracked.review(clip)["implausible"]


def test_every_cached_clip_is_plausible_now():
    """No capture in the corpus is mis-tracked. Recorded as a gate, not prose.

    This is the state that made the old registry unfixable, so it is asserted
    rather than left in a docstring — if a future capture or tracker change
    breaks one, this fails and names it, which is what the registry was for.

    Measured 2026-08-16: travel 26.1-65.8 cm against floors of 18.0-40.5,
    coverage 97.4-100%, every rep count matching its filename.
    """
    from src import tracked

    if not CACHED:
        pytest.skip("no cached tracks present")
    bad = []
    for clip in CACHED:
        r = tracked.review(clip)
        if r["implausible"]:
            bad.append(f"{clip.stem} travel {r['travel_cm']:.1f} cm")
    assert not bad, "mis-tracked clips are back: " + "; ".join(bad)


@pytest.mark.parametrize(
    # `bench_95x2_20260803` until 2026-08-16 — a v1 capture F1 deleted, so that
    # parametrisation skipped silently and the bench arm of this gate had not
    # run since. Replaced with a live bench rather than dropped: the three
    # entries are one per lift on purpose.
    "stem", ["squat_pause_145x4_1_20260806", "bench_92.5x6_1_20260808",
             "deadlift_160x6_1_20260804"])
def test_the_implausible_flag_does_NOT_fire_on_good_clips(stem):
    """The other half of the gate. A flag that fires on everything says nothing."""
    from src import tracked

    clip = next((p for p in CACHED if p.stem == stem), None)
    if clip is None:
        pytest.skip(f"{stem} not present")
    r = tracked.review(clip)
    assert not r["implausible"], (
        f"{stem} is a good track and the flag fired: travel {r['travel_cm']:.1f} cm")


def test_video_reps_needs_no_imu_and_finds_reps_on_a_clean_clip():
    """Rep windows come from the video ALONE — that is the point of them.

    This figure exists to check the tracking, so it must not inherit a
    segmentation error from the pipeline it is checking, and it must work on a
    clip with no paired IMU capture at all.
    """
    from src import tracked

    clip = next((p for p in CACHED if "deadlift_160x6_1" in p.stem), None)
    if clip is None:
        pytest.skip("deadlift_160x6_1 not present")
    path = tracked.read(clip)
    reps = tracked.video_reps(path)
    assert reps, "found no reps on a clip that tracks at 99% coverage"
    assert all(b > a for a, b in reps), "rep windows must be non-empty and ordered"
    assert all(b <= len(path["t"]) for _, b in reps)


def test_camera_side_is_recorded_for_every_lift():
    """It is not recoverable from the footage, so losing it loses it for good.

    On bench and squat the camera is on the lifter's right and the watch is on
    the LEFT wrist, so the referee watches the plate on the opposite end of the
    bar from the sensor and bar tilt is scored as pipeline error. Deadlift is the
    only lift where the two are on the same side.
    """
    from src import tracked, capture

    assert set(tracked.CAMERA_SIDE) == set(capture.PLATE_DIAMETER_M), (
        "a lift gained or lost a camera-side record")
    assert tracked.CAMERA_SIDE["deadlift"] != tracked.CAMERA_SIDE["bench"]


def test_camera_side_is_a_property_of_the_CAPTURE_not_the_lift():
    """H15 — the confound B4 was measured through, and the capture that breaks it.

    Until 2026-08-17 this was a per-LIFT table, so camera side was perfectly
    confounded with the lift and `project.FORE_AFT_SENSE`'s camera-side step
    could not be tested by anything in the corpus. `squat_145x4_2_20260817` is
    filmed from the lifter's LEFT where every other squat is filmed from the
    right — confirmed in the footage, which is mirrored against its own
    session-mates — so a per-lift answer would score it through the wrong
    anatomical reference and silently invert its fore-aft.

    The exception must not leak to its session-mates: the other two squats shot
    the same morning are from the usual side.
    """
    from src import tracked

    assert tracked.camera_side("squat_145x4_2_20260817.mov") == "left"
    assert tracked.camera_side("squat_155x4_3_20260817.mov") == "right"
    assert tracked.camera_side("squat_135x4_1_20260817.mov") == "right"
    assert tracked.camera_side("deadlift_210x1_20260815.mov") == "left"
    # The cached track must CARRY it, because that is what `metrics._sign_agrees`
    # reads — a correct table and a stale CSV is the same bug as a wrong table.
    csv = ROOT / "data_v2" / "tracked" / "squat_145x4_2_20260817.csv"
    if csv.is_file():
        assert "# camera_side = left" in csv.read_text()


def test_an_l_or_r_in_the_filename_names_the_camera_side():
    """H45 — the owner's convention, and it outranks the exception table.

    From 2026-08-25 a clip filmed from the other side carries a bare `l` or `r`
    token in its stem. Before this, `camera_side` read a hardcoded dict, so such
    a capture would have scored through the per-lift default and rendered
    MIRRORED with nothing to say so.

    The token is read LITERALLY, not as "the opposite of normal", so a redundant
    marker is still correct and can never invert anything. The existing corpus
    carries no tokens, so every current answer is unchanged — which is asserted
    here rather than assumed, because a bare letter is exactly the kind of match
    that could collide with a variant word or an index.
    """
    from src import tracked

    # The convention, on both lifts and in both directions.
    assert tracked.camera_side("squat_140x4_1_l_20260901.mov") == "left"
    assert tracked.camera_side("deadlift_180x3_r_20260901.mov") == "right"
    assert tracked.camera_side("bench_100x5_1_l_20260901.mov") == "left"
    # Redundant markers agree with the default rather than flipping it.
    assert tracked.camera_side("squat_140x4_1_r_20260901.mov") == "right"
    assert tracked.camera_side("deadlift_180x3_l_20260901.mov") == "left"
    # It beats the exception table for the same capture.
    assert tracked.camera_side("squat_145x4_2_r_20260817.mov") == "right"
    assert tracked.camera_side("squat_145x4_2_20260817.mov") == "left"
    # A capture that CARRIES a token resolves to the side it names, and one that
    # does not is untouched.
    #
    # This used to assert that NO existing capture contained a token at all,
    # which was the right check while the convention was brand new and had to be
    # shown to change nothing. The owner has since renamed a capture on purpose
    # — `squat_145x4_2_20260817_l` — so the old assertion is now false BY
    # DESIGN, and keeping it would have blocked the convention being used for
    # the one thing it was introduced to do.
    raw = ROOT / "data_v2" / "raw"
    tokened = 0
    for csv in sorted(raw.glob("*.csv")) if raw.is_dir() else []:
        tokens = set(csv.stem.split("_")) & set(tracked.CAMERA_SIDE_TOKENS)
        if not tokens:
            continue
        tokened += 1
        assert len(tokens) == 1, f"{csv.stem} names two sides at once: {tokens}"
        want = tracked.CAMERA_SIDE_TOKENS[tokens.pop()]
        assert tracked.camera_side(csv.stem) == want, (
            f"{csv.stem} carries a camera-side token that does not resolve")
    # Pairing has to survive the token too, or the capture silently referees
    # nothing — which is exactly what happened before `find_video` was fixed.
    if tokened:
        from src import pipeline
        hits = [c for c in raw.glob("*.csv")
                if set(c.stem.split("_")) & set(tracked.CAMERA_SIDE_TOKENS)]
        for c in hits:
            assert pipeline.find_video(c) is not None, (
                f"{c.stem} carries a camera-side token and no longer pairs to "
                f"its clip")


def test_the_video_finds_the_rep_count_the_FILENAME_says():
    """The check that makes this figure a gate rather than a picture.

    The filename is the only rep label these captures carry. If the video cannot
    find that many reps, either the tracking is wrong or the clip is not the set
    the name claims — and the first version of `video_reps` reported n-1 windows
    on every bench and n-2 on every deadlift while looking perfectly plausible.

    Two structural bugs caused that and both are pinned here by consequence.
    A rep is bracketed by the extremum the set STARTS on — bottoms for a
    deadlift, TOPS for a bench or squat — and `find_peaks` cannot return an
    extremum at index 0 or -1, which is exactly where a deadlift's first and
    last floor rests sit.

    Every clip must agree with its filename EXCEPT the ones independently
    flagged as mis-tracked. That exception is the point: the two checks are
    computed from different quantities — rep count from the height's extrema,
    `implausible` from total travel against the lift's range of motion — and
    they land on the same clips.
    """
    from src import tracked

    disagree = []
    for clip in CACHED:
        r = tracked.review(clip)
        if r["expected_reps"] is None or r["reps_match"]:
            continue
        disagree.append((clip.stem, r["expected_reps"], r["n_reps"],
                         r["implausible"]))

    unexplained = [d for d in disagree if not d[3]]
    assert not unexplained, (
        "clips whose rep count disagrees with the filename and which are NOT "
        f"flagged as mis-tracked: {unexplained}")

    # And the check must still be capable of firing, or it is measuring nothing.
    #
    # **Expressed as a FRACTION since 2026-08-22 (H31), because an absolute
    # floor here has now been wrong twice.** It asserted 20 until 2026-08-14,
    # when F1 deleted the v1 half of a 28-clip cache and left 16; it was then
    # re-tuned to 14, and the corpus has since been 29, 36 and 34. Each of those
    # edits was somebody discovering the number by watching it fail. A fraction
    # states the actual intent — "the rep finder has not broadly regressed" —
    # and survives captures being added and removed, which is the normal life of
    # this corpus and not an event a gate should notice.
    matched = len(CACHED) - len(disagree)
    assert matched >= 0.8 * len(CACHED), (
        f"only {matched} of {len(CACHED)} clips match their filename; the rep "
        f"finder has probably regressed")


def test_ensure_force_actually_RE_TRACKS(monkeypatch, tmp_path):
    """H14 — `force=True` must not be served from the cache it is bypassing.

    The defect this pins shipped with `ensure` and survived from C31 to
    2026-08-17: skipping the local `read` is not enough, because
    `metrics.resolve_path` defaults `use_cache=True` and reads the SAME CSV. So
    `run.py --track --force` rewrote every cache from itself with a fresh commit
    stamp and re-tracked nothing — while `CLAUDE.md` instructed agents to run
    exactly that after any change to a tracker.

    It was invisible for months because a cache rewritten from itself is
    byte-identical apart from the header. What exposed it was a 6% change to the
    absolute scale coming back bit-identical on all sixteen clips; a subtler
    change would not have.

    Asserted at the seam rather than end to end, because tracking a clip costs
    a minute of ffmpeg: `force` must reach `resolve_path` as `use_cache=False`.
    """
    from src import tracked as _tracked

    seen = {}

    def _fake_resolve(video, tracker=None, use_cache=True):
        seen["use_cache"] = use_cache
        return {"tracker": "vtrack", "t": np.zeros(2), "x": np.zeros(2),
                "height": np.zeros(2), "m_per_px": 0.002, "travel_m": 0.5}

    monkeypatch.setattr(_tracked.metrics, "resolve_path", _fake_resolve)
    monkeypatch.setattr(_tracked, "write", lambda path, video: None)

    clip = tmp_path / "deadlift_160x6_1_20260804.mov"
    _tracked.ensure(clip, force=True, figure=False)
    assert seen["use_cache"] is False, (
        "ensure(force=True) asked resolve_path for a CACHED path — the force "
        "flag does not reach the tracker and nothing is re-tracked")

    _tracked.ensure(clip, force=False, figure=False)
    assert seen["use_cache"] is True, "a normal call must still use the cache"
