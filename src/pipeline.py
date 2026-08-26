"""
The driver. Runs the nine steps in order on one capture.

This did not exist until now, which is worth stating plainly: every real-data
result in this project had been produced by ad-hoc scripts living outside the
repo (`analysis/README.md` admits as much). "The pipeline" was a set of modules
that had never been executed end to end against a gym capture.

Two consequences of that, both fixed here:

`io.check_log` and `segment.quality_flags` were dead code. Both were written,
both were sound, and neither was called by anything but a test — so the
sampling-irregularity, quaternion-norm and high-g warnings never reached a
human. `check_log` fires on `deadlift_180x3` and nobody had ever been told.

Stages that are not implemented used to be invisible. `correct.apply_offset`,
`project.project_to_plane` and `project.confidence` all raised
`NotImplementedError`, so the pipeline genuinely could not complete. `run`
records that as a blocked stage and returns everything it did manage, rather
than throwing and losing the stages that worked. A partial result you can see
is worth more than an exception.

**As of 2026-07-30 nothing raises, and all nine steps run.** That is a
statement about coverage and about nothing else. `blocked` now empties on every
capture in `data/raw/` that segments at all, and the pipeline is still 5-15x
outside its horizontal spec (P2) with a display axis whose sign it cannot
resolve (B4, closed 2026-08-16). A completing pipeline is not a working one; read `confident` and
the vs-video numbers, not the absence of blocked entries.

The result dict is deliberately fat. Every intermediate stays in it, because
the recurring failure in this project has been a stage that looked fine from
its output and was wrong in the middle.

A3's metrics run here too, after the nine steps, though they are not steps —
they judge the steps. `dispersion` always; `vs_truth` when a video is supplied.
Both land in the same dict and both are printed by `summary`, because a number
nobody sees is how this pipeline came to fail while every stage passed.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from . import (calibrate, correct, integrate, io, metrics, orient, project,
               segment, capture)

# The optional middle token is a lift variant — bench_spoto_90x5. Without it
# `expected_reps` returned None for all three of the 2026-07-30 benches, so the
# rep-count gate silently skipped them and a 6-window segmentation of a 5-rep
# set went unnoticed until the ROM bound caught it.
REP_LABEL = re.compile(r"^(bench|squat|deadlift)(?:_[a-z]+)*_[\d.]+x(\d+)")


def expected_reps(path: str | Path) -> int | None:
    """Rep count encoded in the filename, e.g. deadlift_155x6_2 -> 6.

    Not truth in any deep sense, but it is the only label the captures carry
    and it is what the segmentation gate is written against, so a run that
    disagrees with it should say so.
    """
    m = REP_LABEL.match(Path(path).name)
    return int(m.group(2)) if m else None


def find_video(path: str | Path, video_dir: str | Path | None = None) -> Path | None:
    """The clip filmed alongside a capture, or None.

    Paired by name: the video's stem is a prefix of the CSV's, because the CSV
    carries a capture timestamp the video does not
    (deadlift_155x6_1_20260728.mov -> deadlift_155x6_1_20260728_122828.csv).
    Nothing enforces that convention, so a miss returns None rather than
    guessing at a pairing — comparing a capture against the wrong set's video
    would produce a confident, meaningless number.

    **A capture keeps its own dataset's video (C17, 2026-08-02.)** A CSV in
    `data_v2/raw/` is paired against `data_v2/video/`, not `data/video/`, and
    the search never crosses between the two. That is not tidiness: the datasets
    are refereed by different trackers — `data/video/` has no markers on the
    plate and `data_v2/` is filmed for them — so a cross-dataset pairing would
    hand `metrics.resolve_path` footage its inferred tracker cannot read, and
    the failure would arrive as a tracking error rather than as the pairing
    mistake it is. Explicit `video_dir` still wins, for tests and for one-offs.
    """
    from . import tracked

    path = Path(path)
    if video_dir:
        root = Path(video_dir)
    else:
        # data/raw -> data/video, data_v2/raw -> data_v2/video. The dataset is
        # the CSV's grandparent, whatever it is called.
        dataset = path.resolve().parents[1]
        root = dataset / "video"
    if not root.is_dir():
        return None
    # A CAMERA-SIDE SUFFIX still pairs (H52, 2026-08-26). The owner's convention
    # appends a bare `l` or `r` to the VIDEO stem when a clip is filmed from the
    # unusual side — `squat_145x4_2_20260817_l.mov` — and the CSV carries no such
    # token, so the prefix test below fails on exactly the clips the convention
    # was introduced to make legible. It returned None, and this function
    # returning None is silent by design, so that capture refereed nothing and
    # said nothing about it. Strip the token before comparing.
    def _pair_stem(v):
        stem = v.stem
        head, _, last = stem.rpartition("_")
        return head if head and last in tracked.CAMERA_SIDE_TOKENS else stem

    hits = sorted((v for v in root.glob("*.mov")
                   if path.stem.startswith(_pair_stem(v))),
                  key=lambda v: len(_pair_stem(v)), reverse=True)
    return hits[0] if hits else None


def run(path: str | Path, wrist_offset: np.ndarray | str | None = "auto",
        video: str | Path | None = None, drift_tilt: bool = True,
        anatomical_axis: bool = True) -> dict:
    """Run every stage that can run. Never raises on an unimplemented stage.

    `drift_tilt` and `anatomical_axis` are H8 and H9, both ON as of 2026-08-16,
    and together they take the deadlift horizontal from a median 4.97 cm to
    2.26 — within 0.20 cm of the best display axis that exists for those paths.
    Each has its mechanism written where it lives (`correct.fit_drift_tilt` and
    `project.anatomical_axis`) rather than here. What matters at this level:

    * they fix DIFFERENT things and therefore compose. 5b repairs a path error
      that GROWS through a set; step 8's axis repairs a projection that was
      picking the drift's own direction. `deadlift_185x3` is the proof — no path
      fix moves it at all (10.72 -> 10.69, its drift does not grow) and the axis
      alone takes it to 2.02 against a best-possible 1.89.
    * **neither is gated on the lift**, and for different reasons. 5b is
      self-limiting: it finds |beta| of 0.001-0.008 deg/s on bench and squat
      because there is no growing drift there, against 0.008-0.051 on deadlift. The axis is geometric and holds
      wherever a hand grips a bar.
    * **two deadlifts get WORSE and it is recorded rather than smoothed.**
      `deadlift_150x4_1` 2.66 -> 3.14 is the capture nearest its own null, with a
      best-possible axis of 2.24, so there was nothing to win. `deadlift_170x4_3`
      5.54 -> 7.76 is the capture whose video clock fits 22.8% drift at a 216 ms
      residual and whose score is untrustworthy either way.
    * **the axis is DIRECTED as of 2026-08-16 (B4), by one of TWO routes as of
      2026-08-24 (H44), and `axis_sense_source` says which.**
      `project.anatomical_axis` turns the line into a direction, and as of H52
      (2026-08-26) it does so from the WATCH SCREEN NORMAL alone — the per-lift
      `FORE_AFT_SENSE` table is gone, because two of its three entries were this
      rule already. Bench and deadlift are bit-identical either side; every
      squat inverts. `vs_truth` reports `sign_agrees_with_geometry`, checked
      against the video through `tracked.CAMERA_SIDE`, and that reads **12 of
      18**, with squat itself at 6 of 10 against 4 of 10 before. Squat's
      fore-aft DIRECTION is still an open problem — see
      `project.SCREEN_NORMAL_SIGN` and `TASKS.md`.
    * **nothing crosses `beats_null` on deadlift yet, 0 of 6.** `160x6_2` at 1.72
      against a 1.54 null is close where it was 4.40, but no deadlift is yet
      demonstrably better than drawing a straight vertical line.
    * **and every corrected number is now inside the referee's own resolution.**
      `src/vtrack/` wanders a median 3.0 cm of fore-aft while the bar is STILL at
      lockout, so this corpus can no longer measure the deadlift horizontal. That
      is the next binding constraint and it is a capture problem, not a code one.

    Pass either False for the pre-2026-08-16 behaviour.

    `wrist_offset` is `d` from step 6, in body coordinates. **It defaults to
    `"auto"`, which looks the measured `d` up by lift from
    `correct.WRIST_OFFSET_M` (owner's tape, 2026-08-06) and APPLIES it.** Pass
    `None` to get the old behaviour back.

    **Why it is on, and the reason is not the metric (owner, 2026-08-06).**
    This project reconstructs the BAR path and the sensor is on the WRIST.
    `R(t).d` is the only term separating the two, so omitting it does not
    produce a more cautious answer — it produces an answer to a different
    question. A measured geometric term is not optional because a summary
    statistic is ambivalent about it.

    What the evidence says, stated so this is not oversold. `d` improves
    horizontal rms on 3 of 3 deadlifts (7.22/4.55/11.44 -> 6.65/4.39/10.61 cm)
    and bench VERTICAL on 6 of 6 by ~20-25%. Bench HORIZONTAL is a coin flip.
    But the split is not random: `d` improves horizontal on **5 of the 6
    captures whose display axis step 8 can actually find**, and hurts the 3 it
    cannot — and on those three the axis TURNS 23-50 degrees when `d` is
    applied, so the before and after numbers are not measured along the same
    line. That is a step-8 identifiability problem showing up in a step-6
    metric, not evidence against `d`.

    **What switching this on actually bought, measured: three more captures
    crossed `beats_null = 1.0`.** All SEVEN template-refereed benches now beat
    a flat vertical line, where C10 had THREE of them losing — including the
    three 2026-07-30 paused benches that were the worst of the seven
    (0.72 / 0.80 / 0.92). The three deadlifts still lose and remain xfail.
    That is the strongest single piece of evidence for this default.

    **And it sits in unresolved tension with the marker-refereed benches, which
    is recorded rather than smoothed.** C32 nominated the PAUSE as the lead,
    because both `data_v2` captures where `d` hurt are paused benches. But `d`
    IMPROVED all three paused benches under the template referee. So the split
    that survives is by REFEREE (template helped uniformly, markers mixed), not
    by whether the press was paused — and neither referee has been shown right.
    The regressing benches are also filmed from the side OPPOSITE the watch, so
    their referee tracks the far end of the bar (C31). Open.

    The SCALE was checked and is NOT it: C32 swept `bench_spoto_95x5_1`'s
    referee scale over a 47% span and `d` made it worse at every point, so the
    dissent is scale-invariant. That capture's 0.68-of-plate-radius warning is
    `capture.find_plate` mis-detecting the rim, not the stickers, and the capture
    is fit to referee.

    B2's finding is not superseded and should not be re-tried: `d` cannot be
    FITTED from the video, the objective is flat and the fit absorbs P3.
    C31b reproduced that from the other direction — position rms is monotone in
    |d| out to three times the tape on every capture, so there is no interior
    optimum for an optimiser to find. Pass the measured constant; do not solve
    for it.

    **Every number recorded in the docs before 2026-08-06 was measured with
    this OFF.** When comparing against `FINDINGS.md`, pass
    `wrist_offset=None` or you are comparing two different quantities.

    `video` turns on A3's metrics. Both are computed outside the nine steps
    because they judge the pipeline rather than being part of it, and both are
    recorded as blocked with a reason rather than raising, on the same
    principle as the stages: a partial result you can see beats an exception.
    """
    result: dict = {"path": str(path), "blocked": [], "notes": []}

    # 0 --- load ------------------------------------------------------------
    log = io.load_log(path)
    result["log"] = log
    result["warnings"] = io.check_log(log)
    result["expected_reps"] = expected_reps(path)

    # 1 --- calibration -----------------------------------------------------
    bias, info = calibrate.gyro_bias(log)
    result["gyro_bias"] = bias
    result["gyro_bias_info"] = info

    # 2-3 --- attitude and world frame --------------------------------------
    quat = orient.correct_attitude(log, bias)
    world = orient.to_world(log["accel"], log["quat"], quat)
    accel_bias = calibrate.accel_bias(world, log)
    world = world - accel_bias
    result["quat"] = quat
    result["accel_bias"] = accel_bias
    result["world_accel"] = world

    # 4 --- integrate -------------------------------------------------------
    velocity, position = integrate.integrate(world, log["dt"])
    result["velocity"] = velocity
    result["position"] = position

    # Two corrections have been tried here and both lost, for the same reason.
    #
    # B7 anchored velocity and vertical position to the floor impacts:
    # horizontal 5.1/9.2/15.4 -> 10.4/7.4/10.2 cm, vertical -> 15.3/18.0/4.5.
    # B6's splice removed the velocity error across the impact window instead,
    # and it WORKED on what it targeted — vertical momentum closure -0.778 ->
    # -0.049 m/s — while leaving horizontal bit-identical (a column-2 correction
    # cannot move a metric that reads columns 0 and 1) and pushing per-rep
    # vertical ROM to 82.6 cm against a 61 cm ceiling.
    #
    # The shared reason: the impact is ONE INSTANT PER REP and step 7's detrend
    # constrains position across the whole rep. A sparse true constraint does
    # not substitute for a dense false one — measured directly, splicing all
    # three axes and then closing vertical only gives 28.5/18.0/61.4 cm.
    #
    # `segment.rest_instants` survives both because it is validated against
    # video and `metrics.momentum_closure` is built on the same idea. Neither
    # correction does. See TASKS.md B7 and B6, analysis/22 and analysis/32.

    # 5 --- segment ---------------------------------------------------------
    impacts = segment.impact_anchors(log)
    # `position` is what turns on `segment._upright`, the fore-aft check that
    # splits a real rep from a setup movement when there is no majority of reps
    # to out-vote it. Step 4's position, not step 6's bar path: this runs before
    # the wrist offset is applied and must not depend on it.
    bounds = segment.rep_bounds(log, velocity[:, 2], position=position)
    result["bounds"] = bounds
    result["quality"] = segment.quality_flags(log, bounds)
    result["impacts"] = impacts

    if result["expected_reps"] is not None and len(bounds) != result["expected_reps"]:
        result["notes"].append(
            f"found {len(bounds)} reps, filename says {result['expected_reps']}")

    # 5b --- the drift tilt, fitted from the set itself (H8) -----------------
    #
    # ON by default. The mechanism is in `correct.fit_drift_tilt` and is not
    # repeated here; the short version is that H1 measured the deadlift's
    # invented fore-aft to be a horizontal acceleration GROWING through the set,
    # explaining 84-91% of the error out of sample, and that a growing tilt is
    # the one error shape which must leak first-order into horizontal and only
    # second-order into vertical — a prediction that was tested and held.
    #
    # **It is numbered 5b for where it RUNS, not for what it corrects, and the
    # ordering is a judgement.** It corrects the ATTITUDE, so it belongs beside
    # steps 2-3; but the fit needs rep windows, so it cannot precede step 5, and
    # an ordered list a reader follows should be in execution order. The rep windows are NOT
    # recomputed afterwards, even though the corrected velocity would give
    # slightly different ones: `segment.rep_bounds` is validated at 16/16
    # captures and 64/64 reps against the video ON THE UNCORRECTED velocity, and
    # re-running it here would put a validated stage downstream of an unvalidated
    # one and risk that count to buy nothing. If a future change re-segments,
    # the rep count is the thing to watch.
    #
    # Not gated on the lift, because it is self-limiting: `beta` comes out
    # 0.001-0.007 deg/s on bench and squat, where there is no growing drift to
    # find, against 0.008-0.051 on deadlift. Pass `drift_tilt=False` for the old
    # behaviour; read `drift_tilt_info` for what it actually did.
    # `d` is resolved HERE rather than at step 6 because 5b's objective is
    # measured on the BAR path, so the fit and the shipped path must use the
    # same lever arm. Resolving it twice is how they would drift apart.
    if isinstance(wrist_offset, str) and wrist_offset == "auto":
        try:
            wrist_offset = correct.WRIST_OFFSET_M[capture.lift_of(path)]
        except (ValueError, KeyError):
            # Drop tests and stationary logs are not a lift and have no d.
            wrist_offset = None
            result["notes"].append(
                "step 6 off: cannot tell which lift this is, so no measured d "
                "applies. Pass wrist_offset= explicitly if you have one")

    result["drift_tilt"] = np.zeros(3)
    result["drift_tilt_info"] = {"fitted": False, "reason": "off"}
    if not drift_tilt:
        result["notes"].append(
            "step 5b OFF: no drift tilt fitted, so a set whose horizontal error "
            "grows through it keeps that growth")
    elif bounds:
        beta, tilt_info = correct.fit_drift_tilt(log, bounds, wrist_offset)
        result["drift_tilt"] = beta
        result["drift_tilt_info"] = tilt_info
        if tilt_info["fitted"] and np.any(beta):
            quat = correct.apply_drift_tilt(quat, log["t"], beta,
                                            tilt_info["anchor_t"])
            world = orient.to_world(log["accel"], log["quat"], quat)
            world = world - calibrate.accel_bias(world, log)
            velocity, position = integrate.integrate(world, log["dt"])
            result["quat"] = quat
            result["world_accel"] = world
            result["velocity"] = velocity
            result["position"] = position

    # 6 --- wrist-to-bar offset ---------------------------------------------
    #
    # ON by default as of 2026-08-06 (C31), on the owner's instruction, and the
    # reason is the one that outranks the metric: **this project reconstructs
    # the BAR path, and the IMU is on the wrist.** `R(t).d` is the only thing
    # standing between the two. Leaving a measured geometric term out does not
    # make the answer more conservative, it makes it an answer to a different
    # question — and one nobody asked.
    #
    # It was off before only because `d` was unmeasured; the owner tape-measured
    # it and it is `correct.WRIST_OFFSET_M`. Read that constant's docstring for
    # the sign derivation before touching this.
    #
    # What the evidence actually says, so this is not oversold. Turning it on
    # improves horizontal error on 3 of 3 deadlifts (7.22/4.55/11.44 ->
    # 6.65/4.39/10.61 cm) and bench VERTICAL on 6 of 6 (~20-25%), but bench
    # HORIZONTAL is a coin flip — better on 3, worse on 3. So this is not a free
    # win on the metric and is not claimed as one. It is a correctness fix that
    # the metric is currently too blunt to confirm, on a corpus where two of the
    # three regressing benches are filmed from the side OPPOSITE the watch (C31)
    # and one has an unconfirmed absolute scale.
    #
    # Pass `wrist_offset=None` explicitly to get the old watch-path behaviour
    # back — every pre-C31 number in the docs was measured that way. The "auto"
    # lookup itself happens further up, before step 5b, which needs the same `d`.
    if wrist_offset is None:
        result["notes"].append(
            "step 6 OFF: reconstructing the WATCH path, not the bar path. This "
            "is no longer the default — it was passed explicitly")
        bar = position
    else:
        bar = correct.apply_offset(position, quat, wrist_offset)
    result["wrist_offset"] = wrist_offset
    result["bar_position"] = bar

    # 7 --- per-rep detrend --------------------------------------------------
    #
    # **The quadratic term is ON for bench, on the HORIZONTAL only** (H40,
    # 2026-08-25). `correct.QUAD_LIFTS` carries which lifts and which axes, and
    # the whole argument for the split is beside it. Every other lift takes the
    # linear detrend it always took, bit-identically — the lookup returns None
    # and `detrend_set` passes `order=1`.
    #
    # Read `correct.detrend_rep`'s docstring before changing this: C19 built the
    # same quadratic, applied it to all three axes, and was right to reject it.
    # What is new is the axis restriction, not the term.
    try:
        quad_axes = correct.QUAD_LIFTS.get(capture.lift_of(path))
    except (ValueError, KeyError):
        quad_axes = None
    if bounds and quad_axes is not None:
        reps = correct.detrend_set(bar, bounds, log["t"], velocity=velocity,
                                   order=2, quad_axes=quad_axes)
    else:
        reps = correct.detrend_set(bar, bounds, log["t"]) if bounds else []
    result["quad_axes"] = quad_axes
    result["reps"] = reps

    # Vertical ROM against what the lifter can actually move the bar through.
    # The first external check bench and squat have ever had — every other gate
    # in this project needs deadlift floor impacts or video, and bench and squat
    # have neither. It is weak (a bound, not a measurement) and it is one-sided
    # per rep, but it is external, and it catches the two things a rep window
    # can get wrong that a count cannot see: spanning too much, and too little.
    #
    # Worth knowing where this is measured. Before step 7 the same quantity is
    # off by metres — deadlift_155x6_1 runs 100 cm on rep 1 to 1939 cm on rep 6 —
    # so it is the detrend that makes vertical dimensionally sane at all, and
    # this check does not vouch for anything upstream of it.
    result["rep_rom_m"] = [float(r[:, 2].max() - r[:, 2].min()) for r in reps]
    try:
        lift = capture.lift_of(path)
    except ValueError:
        result["notes"].append("no ROM check: cannot tell which lift this is")
    else:
        result["warnings"].extend(capture.rom_flags(lift, result["rep_rom_m"]))

    # 8 --- display axis -----------------------------------------------------
    #
    # `confident` gates plot.py's 4x horizontal stretch and NOTHING else. It
    # asks whether the axis is identifiable, not whether the path along it is
    # right — see project.confidence, which is explicit that no function of a
    # ratio and an excursion can ask the second question. The sign of the axis
    # is resolved as of 2026-08-16 (B4) from the wrist, the grip and the
    # attitude, and checked against the video on 8 of 9 checkable captures.
    if reps:
        axis, ratio, excursion = project.principal_axis(reps)
        # H9. The variance axis is not the fore-aft axis: H2 measured it sitting
        # 4 degrees from the axis of the INVENTED parabola alone, with 11 of 13
        # captures outside this module's own 20-degree tolerance, on all three
        # lifts. `anatomical_axis` reads the direction off the attitude instead,
        # which the drift cannot reach. `ratio` and `excursion` still describe
        # the VARIANCE axis, because that is what they are statements about —
        # they measure whether the path is horizontally well conditioned, which
        # remains true and remains worth gating on, and pretending they describe
        # a geometric axis they were not computed from would be worse than
        # leaving them alone. See `confidence`, which is explicit that the ratio
        # says nothing about accuracy.
        if anatomical_axis:
            # The lift is passed so the axis comes back DIRECTED — B4, closed
            # 2026-08-16. Without it the axis is a line and the rendered path
            # can silently mirror, which `plot.py` correctly calls worse than no
            # path at all. A capture whose lift cannot be named still gets the
            # undirected axis rather than a guessed direction.
            try:
                lift_name = capture.lift_of(path)
            except ValueError:
                lift_name = None
                result["notes"].append(
                    "step 8 axis is UNDIRECTED: cannot tell which lift this is, "
                    "so the fore-aft sign is unresolved and the path may mirror")
            try:
                axis = project.anatomical_axis(quat, bounds, lift=lift_name)
                # SQUAT'S FORE-AFT SIGN IS UNRESOLVED (H44/H47). Said on every
                # squat result rather than left to the docs, because the failure
                # is a MIRRORED path and nothing downstream can see it.
                if lift_name == "squat":
                    result["notes"].append(
                        "step 8's fore-aft sign is UNRESOLVED on squat: the "
                        "per-lift constant agrees with the video on 5 of 10 "
                        "sets, so this path may be mirrored. No fixed wrist "
                        "convention fixes it — see project.anatomical_axis")
            except ValueError as e:
                result["notes"].append(f"step 8 fell back to max variance: {e}")
        else:
            result["notes"].append(
                "step 8 using MAX VARIANCE: on this corpus that axis is the "
                "drift's own axis on 11 of 13 captures (H2)")
        result["axis"] = axis
        result["axis_ratio"] = ratio
        result["excursion"] = excursion
        result["planar"] = project.project_to_plane(reps, axis)
        result["confidence_reasons"] = project.confidence_reasons(
            ratio, excursion, n_reps=len(reps))
        result["confident"] = not result["confidence_reasons"]
    else:
        result["blocked"].append("steps 8-9: no reps to project")

    # 9 --- plot -------------------------------------------------------------
    # `planar` is what step 9 consumes; rendering it is run.py's job, because a
    # library function that imports matplotlib to return a dict is a trap.

    # A3 --- metrics. Not a pipeline step; the thing that judges the steps. ---
    if len(reps) >= 2:
        result["dispersion"] = metrics.dispersion(reps, log["t"], bounds)
    elif reps:
        result["notes"].append("dispersion needs >=2 reps")

    if video is not None:
        try:
            result["vs_truth"] = metrics.vs_truth(result, video)
        except (ValueError, FileNotFoundError) as e:
            result["blocked"].append(f"A3 vs_truth: {e}")

    return result


def summary(result: dict) -> str:
    """One capture, as text. Everything a human needs to judge the run."""
    log = result["log"]
    lines = [
        f"{Path(result['path']).name}",
        f"  {len(log['t'])} samples, {log['t'][-1]:.1f} s at {log['fs']:.1f} Hz",
    ]

    for w in result["warnings"]:
        lines.append(f"  WARNING  {w}")

    info = result["gyro_bias_info"]
    deg = 180.0 / np.pi
    lines.append(
        f"  gyro bias measured {np.array2string(info['raw'] * deg, precision=2)} deg/s, "
        f"applied={info['applied']}")

    n = len(result["bounds"])
    want = result["expected_reps"]
    lines.append(f"  reps found {n}" + (f" / {want} expected" if want else ""))
    lines.append(f"  floor impacts {len(result['impacts'])}")

    # The CAVEAT that used to sit here explained why the strap-resonance
    # rejections should not be trusted. #14 removed the flag rather than the
    # caveat: it rejected 33 of 73 real reps and fired hardest on the lift with
    # no floor impact at all. See segment.quality_flags.
    bad = [q for q in result["quality"] if not q["ok"]]
    if bad:
        for q in bad:
            lines.append(f"  REJECT rep at {q['rep']}: clipped")
    elif n:
        lines.append(f"  quality  all {n} reps pass")

    if "axis_ratio" in result:
        lines.append(f"  display axis ratio {result['axis_ratio']:.1f}, "
                     f"excursion {result['excursion'] * 100:.1f} cm")
        # The verdict with its reason, never the verdict alone: "low
        # confidence" is a conclusion and the reason is the evidence for it.
        # And say what confidence does not cover, every time, because the
        # failure this project keeps repeating is a pass mistaken for a proof.
        if result["confident"]:
            lines.append("  confident  axis is identifiable; the 4x stretch is "
                         "allowed. This says NOTHING about accuracy — see "
                         "project.confidence — and the axis SIGN is unresolved "
                         "(B4) — RESOLVED 2026-08-16 unless a note above says "
                         "the axis is undirected")
        else:
            for why in result["confidence_reasons"]:
                lines.append(f"  LOW CONFIDENCE  {why}")

    report = metrics.summary(result.get("dispersion"), result.get("vs_truth"))
    if report:
        lines.append(report)

    for note in result["notes"]:
        lines.append(f"  NOTE  {note}")
    for b in result["blocked"]:
        lines.append(f"  BLOCKED  {b}")

    return "\n".join(lines)
