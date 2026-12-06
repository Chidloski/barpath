# Findings — what works and what does not

**This file is a VERDICT LIST, not a diary.** One entry per mechanism, saying whether it earned its
place and what it cost. If you want to know why the pipeline is shaped the way it is, or whether an
idea has already been tried and lost, it is here. If it is not here, it has not been measured.

Rewritten on 2026-08-23 (H32) on the owner's instruction. It had reached 9,407
lines, 6,800 of them a reverse-chronological log with one entry per task — an
account of *when* things were learned, which nobody needs, wrapped around the
verdicts, which everybody does. The verdicts are below. **The narrative is in
`git log` and in the module docstrings**, which is where a reader who needs the
derivation of one mechanism will actually look; `git show` the commits named
here for the full working.

**Do not turn this back into a diary.** No dated task entries, no "H29 said X then H30 said Y".
When a finding is overturned, rewrite the entry and say what it replaced in a sentence — the
correction belongs in the verdict, not stacked beneath it. `tests/test_docs.py` gates the shape.

---

## Reading a number here

Eight standing facts. A figure taken before one of them is measuring a different
quantity, so check the date before you quote.

1. **Step 6 (`R(t)·d`, the wrist-to-bar offset) has been ON since 2026-08-06.**
   Anything earlier scores the reconstructed **watch** path. Reproduce an old
   figure with `wrist_offset=None`.
2. **The video referee's absolute scale changed on 2026-08-17**: +4.9% bench,
   +6.1% deadlift, +11.4% squat. Every metre figure against video before that
   date is on the old ruler. It cut median vertical error 3.92 → 2.71 cm.
3. **The video path has been CONDITIONED since 2026-08-22** — impossible frames
   rejected, light order-2 smoothing. `bar_path(condition=False)` reproduces the
   old behaviour. It moved no vertical figure (travel median −0.004 cm).
4. **The v1 corpus was deleted on 2026-08-14** — `data/raw/`, `data/video/`,
   `data/synthetic/`, `truth.py`. Findings measured on it **cannot be
   re-derived** and cannot referee a change.
5. **There is one video referee, `src/vtrack/`**, since 2026-08-19. `markers.py`
   and `truth.py` are gone; nothing scored under them can be re-run.
6. **The corpus is 34 captures** (2026-08-23). Nearly every corpus-wide median
   below is the 29-capture figure from 2026-08-17 and has not been re-measured.
7. **`deadlift_160x6_1_20260818` was captured wearing lifting straps and should
   referee nothing.** The watch moved: it invents 19.9–27.9 cm of per-rep
   fore-aft where its unstrapped same-day twin invents 5.4–7.7 and the bar
   really moved 4.4–6.0. Nothing in the repo marks it — exclude it by hand and
   say so.
8. **Check a `run.py` command exists before quoting it as reproduction.**
   `run.py` carries `FLAGS` and `RETIRED` tables and refuses both cases by name.

---

## What ships

Nine steps, one module each. `CLAUDE.md` has the mechanism; this is the verdict.

| step | module | state |
|---|---|---|
| 0 load log | `io.py` | — |
| 1 gyro bias | `calibrate.py` | **OFF by default.** There is essentially nothing to remove, and applying the pause estimate was worse on 13 of 13 captures. |
| 2–3 attitude, world frame | `orient.py` | — |
| 4 double integrate | `integrate.py` | — |
| 5 segment | `segment.py` | Split by lift class: deadlift on `impact_anchors` from raw acceleration, smooth lifts on integrated velocity. |
| 5b drift tilt | `correct.fit_drift_tilt` | **ON since 2026-08-16.** Self-limiting. |
| 6 wrist→bar offset | `correct.apply_offset` | **ON since 2026-08-06.** |
| 7 per-rep detrend | `correct.detrend` | **ON**, order 1. Load-bearing for its per-rep INDEPENDENCE. |
| 8 display axis | `project.py` | From ATTITUDE, via `anatomical_axis`. Angle per-lift (`BAR_ANGLE_BY_LIFT`: squat −8°, rest 23°). Sign from the WATCH SCREEN NORMAL (the per-lift table is gone) — bit-identical on bench and deadlift, inverts squat, which goes **4 of 10 to 6 of 10 and is still not solved**. |
| 9 overlay plot | `plot.py` | Horizontal stretched 4×. |
| 10 product view | `display.py` | Not a pipeline step. A layer after 9. |

**What it scores, against the video, 29-capture corpus (2026-08-17).** Quote
`beats_null` alongside any horizontal number:

    lift        beats the flat-line null on
    bench                 6 of 7
    squat                 9 of 10
    deadlift              1 of 10      <- and that one is a single

Median vertical error against video: 2.71 cm, inside the ±2–3 cm spec.
Horizontal is the problem, and it is a deadlift problem.

---

## What works

**A per-lift display angle — and squat's SIGN still unresolved (H44).**
Step 8 assumes fore-aft is a fixed direction in watch coordinates and only that vector's
HORIZONTAL projection becomes the axis, so the premise survives as far as the vector lies
flat: 4–6° off horizontal on bench, 0–5° on deadlift, **31–55° on squat**. A tipped vector
amplifies a body-plane rotation and makes it posture-sensitive, putting the shipped axis a
median 62° from video-optimal on squat against 12° on bench, and making its sign a coin toss.

**The LINE is a constant, just not 23°:** squat wants −8°, LOCO returning −12…−4 at held-out
|correlation| 0.75 against 0.62 shipped, where the per-set video-optimal axis reaches only
0.79. Bench and deadlift keep 23°, bit-identical. It costs `beats_null` — squat 8 of 10 → 7 of
10 while the median goes 3.19 → 3.05 cm, because a near-perpendicular axis projects a
FLATTENED curve and rms rewards flatness (H37), so the metric mildly preferred the wrong axis.
Shipped under correctness-outranks-score.

**The SIGN IS THE WATCH SCREEN NORMAL (H52); the `FORE_AFT_SENSE` table is gone.** The axis
points INTO the screen. dot(into-screen, the shipped axis) agrees bench 9/9, deadlift 10/10,
squat 0/12 at |dot| 0.92/0.91/0.39; re-run either side it is bit-identical on 11/11 benches
and 14/14 deadlifts and exactly inverted on 16/16 squats. One rule DERIVES the two assumed
constants and inverts the guessed one: squat **4/10 → 6/10**, corpus 7/13 → 12/18.

**It CAPS at 6 of 10 on squat whatever wrist direction supplies it** — no fixed body direction beats
that over a full-sphere sweep, against bench's 0 of 7 raw. Scored NON-CIRCULARLY (build the axis from
the candidate, then score it against the video) the crown is the better sign reference on a BACK squat
— 6/8 vs the screen normal's 5/8, |corr| 0.755 vs 0.743 — and useless on a deadlift (0.063); on SSB
both are 0/3, so the crown REVERSES with grip, and a per-variant marker is justified but not shipped
on n=3. The underlying reason is the azimuth of every watch axis from the lifter's anterior: circular
consistency **0.22-0.33 on squat against 0.77-0.80 on bench**, moving BETWEEN sets. Displacement rules
do better on squat (majority-positive 8/10, walkout 7/10) but are 3/8 and 6/8 on deadlift and read the
reconstruction's own output: patches. Also eliminated: camera side, a mirrored clip, sync, a stale
cache, and marker locality (H53).

**Step 8's attitude-derived axis (H9), as qualified by H44 above.** The rotation axis is **3–25×
more reproducible** than the video-identified reference it was originally scored against, so its
old "41° median error" was substantially the referee's noise; the evidence it is also roughly
right is deadlift h_rms 4.97 → 3.85 cm, under its own null. Precise is not the same as right, and
H44 is what that distinction eventually cost: reproducible per set, and on squat reproducibly
perpendicular.

**The video referee, `src/vtrack/`.** Uses the owner's prior that the eight stickers lie on a
circle at even spacing **in the search**, not only in the fit — 8-fold rotational symmetry is the
strongest thing separating a plate from rack holes and ceiling strips. Detection is on
*whiteness*, `value × (1 − saturation)`, not brightness. 16 of 16 clips tracked at 0.97–1.00
coverage, 16 of 16 rep counts matching the label. **The strongest evidence is a replication, not a
self-report**: per-rep video fore-aft came out 4.4–6.0 cm on all six deadlifts against an
independent 4.3–6.2, three of them captures the earlier measurement never saw.

**The tape-measured sticker circle.** The plate diameter less 2.0 cm, by construction — a 2.0 cm
sticker placed with its outer edge on the rim puts its centre 1.0 cm inboard. It replaced a
transferred ratio of 0.858 that was calibrated on a *three*-sticker plate stickered to a different
rule. Corroborated independently of the tape: the video read below the IMU's per-rep vertical ROM on
16 of 16 captures at medians 0.926 / 0.924 / 0.936, and the correction takes those to 0.971 / 1.029
/ 0.993.

**`seed.prefer_sticker_ring`.** A plate carries several rings of eight evenly spaced features —
cutouts, bolt circle, and both ends of each sticker — so the 8-fold prior cannot break the tie, and
the radius *is* the pixels-to-metres scale. The sticker ring's blob-ness beats every rival by
3.6–5×. Applied as a tie-break inside a score window only, never as an admission gate.

**Path conditioning.** Rejecting frames that imply motion faster than free fall found four broken
tracks in 36, **two of which nothing in the repo could see** — whole-clip travel cannot detect one bad
frame inside a sound track. Travel changes by a median of −0.004 cm, so the measurement did not move.

**The display layer's averaging.** 1.95 → 1.52 cm, and the whole of it is the
ALIGNMENT, not the averaging.

**Knowing which lift's non-closure is a walk.** Sign-consistency of the per-rep non-closure within a
set, |Σ|/Σ|·|, against the ~1/√n a coin flip gives: **deadlift 0.20 against a chance 0.49** — below
chance, the misses actively cancel, and the set total is +0.44 cm at p = 0.65. The bar is set down in
the same place each rep, so a deadlift SET closes even though its reps do not. Bench (0.54) and squat
(0.73) walk instead, both in the same direction, −3 to −5 cm per set at p = 0.05–0.10. n = 7–9 sets
per lift, so suggestive rather than established — but it says any future closure model must be per-
lift.

**Validating on deadlift first.** Not because the pipeline differs by lift — it does not — but
because deadlift has the most external ground truth: the bar starts at the bumper's radius, 22.25 cm
to bar centre, and ends at a tape-measurable lockout. Bench and squat offer `VERTICAL_ROM_M` bounds
on per-rep travel, which is a bound and not a measurement — it constrains one axis and cannot see
phase — but it is the difference between an unfalsifiable claim and a weak one. Bench has real video
truth too; rank it below deadlift, because its clock sync is a cross-correlation whose accuracy was
measured **on deadlift** and then assumed to hold. `src/plot.py` cites this rule.

---

## What does not work

Do not re-propose these without new evidence. Each cost a session.

**Fitting `d` from the video.** Established once and re-confirmed twice. `d` is
tape-measured and is not a free parameter. Do not reopen the fit.

**Any constant error model, in any frame.** Body-frame accel bias, world-frame tilt, accelerometer
scale, the lever arm, an attitude error growing with |a| — fitted *directly against the answer*,
fifteen parameters reach 1.23 cm against a flat-line null of 1.54–1.68. **Nothing transfers**: every
model collapses to 3.3–4.6 cm under leave-one-out and two make the held-out capture worse. Re-run with
the lever pinned at the tape `d`, the conclusion survives. This is P3, and it is why no estimator for
a constant was ever going to pay off.

**A quadratic per-rep detrend.** Implemented, measured, rejected.

**A continuous (set-wide) detrend.** 8.21 → 17.00 cm. See step 7 above.

**Splicing the floor impact.** The deadlift vertical momentum deficit is
localised to the floor landing alone and a splice does fix it — and still loses,
because the linear detrend cannot absorb a localised correction.

**A per-set tilt correction from the pull anchors.** Built and measured: 2.78 → 5.01 cm, `beats_null`
0.68 → 0.33. **The mechanism is right and the ESTIMATOR is what fails** (2026-08-23): compared against
the acceleration the position error actually implies, the pull- anchor estimate is too large on **9 of
9 deadlifts, by a median of 4.6× and a range of 1.8–23.8×**. Applying a real effect at four times its
size is how a correct mechanism produces that regression. Its direction is right — same sign on every
capture, Spearman +0.32 — but n = 9 at p = 0.41, so there are not enough deadlift sets to fit the gain
without fitting noise. The granularity is also right: the implied acceleration is stable within a set
(sd/|mean| 0.34–0.60, under 1.0 on 22 of 24 sets) and its set mean is negative on 22 of 24, which is
P6's sign result reproduced from position rather than from acceleration. What is missing is a better
estimator, not a better correction.

**Applying the ZUPT velocity correction to all three axes.** It damaged the vertical. The horizontal
ceiling it reaches is `beats_null` 0.77, and it cannot go further because half the horizontal error is
present in the impact-free pull, so nothing sized at the landing can reach it.

**Excising the impact ring on the VERTICAL.** Forbidden: closure error 0.128 → 0.653, worse on 23 of
24. That impulse is real and the IMU captures it at a ratio of 1.04. On the *horizontal* the same
excision is licensed but not proven — 0.256 → 0.153, better on 15 of 24, a 1.7× median improvement and
not a universal one.

**The anatomical cone as a clamp on the display axis.** There is an interior
optimum in the corpus median (2.97 → 2.66 cm at 20–30°) and **it should not be
read**: it is a trade, not a win. Deadlift is best at 0°, bench best unclamped,
and per capture it is mixed.

**Bar tilt from the endcap marker, as a correction.** The endcap offset is real
and large, and 81–96% of it is *perspective* — the bar crosses most of the frame
each rep and the endcap sits nearer the camera. What survives a quadratic
perspective model is 2.0–2.7 px, and the lever from the sticker plane to the bar
centre magnifies that by 2.0–3.7: **1.1–1.7 cm against a ~1 cm spec**. Worse,
the residual is still shrinking as the model improves, so it *bounds* bar tilt
rather than measuring it. Useful as a bound; not a correction.

**The 8-point conic's orientation as a tilt cue.** Unusable in principle, not
for want of a better fit. A circle tilted by θ projects to an ellipse of aspect
cos θ, which at the 1–3° a barbell tilts is 0.01–0.11 px on an 85 px radius.
Second order in the angle. Only the parallax, which is first order, carries
signal.

**WHERE THE HORIZONTAL ERROR COMES FROM: it is the ATTITUDE, at the accuracy
Core Motion actually delivers.** The chain closes against measurements taken
independently years apart:

    the mid-rep bump implies a tilt of      0.13 deg median, 0.35 at p90
    P5 measured attitude error at a hold    0.05 deg opening, 0.14 closing
    P4 measured it on a table               0.018 deg over 10 s
    1 cm of bump at T = 3.1 s needs         0.049 deg

**The tilt the bump implies is the tilt P5 measured.** They were never compared.
And 1 cm needs the attitude **2.7× tighter than Core Motion gives**, so the
horizontal spec is not a modelling problem — it is a sensor-accuracy problem,
and the reconstruction is already close to what the attitude permits. Yaw makes
it worse: gravity cannot constrain it at all and P5 bounds it at 0.0–1.4° per
set, an order of magnitude above what a 1 cm bump allows.

*This is P3 restated with a number. "The error is not a constant in ANY frame"
is what a tilt that varies at Core Motion's own noise level looks like.*

**It is NOT a fixed body-frame vector**, and that is now tested the strong way.
A single 3-vector fitted across all 113 reps — as a wrist-offset error `R(t)·δd`
(step 6) or as a body-frame accel bias `∬R(t)·b` (steps 1–2) — reaches
leave-one-capture-out R² of 0.44/0.46 on bench and **negative on squat, deadlift
and pooled**. C28 reached the same verdict per capture; this reaches it with one
vector against a hundred reps.

**AND THE 'UNIVERSAL SHAPE' OF 2026-08-25 WAS AN ARTEFACT — the entry it
replaces claimed otherwise.** That entry reported PCA over the per-rep error
giving PC1 = 0.79 with a 0.96 parabola overlap, the same curve on every lift,
and read it as a shared physical cause. It is what the CLOSURE forces. Run the
identical PCA on synthetic curves with no shared structure, closed the same way:

    source                          PC1     |overlap with parabola|
    real error                     0.787            0.962
    white noise                    0.328            0.193
    random walk                    0.633            0.974
    double-integrated white noise  0.915            0.998

**Double-integrated noise — which is exactly what integrating an IMU twice
produces — beats the real data on both.** Any smooth function pinned to zero at
both endpoints looks like a bump, so the shape carries no information about
cause. What survives from that entry is the AMPLITUDE, which is real, varies rep
to rep, and is what the correction below estimates.

**Step 7's QUADRATIC term, on bench, fore-aft only. SHIPS as of 2026-08-25.** `correct.QUAD_LIFTS`.
The term itself is C19's — a quadratic pinned by the rep's own endpoint velocity difference, no new
anchor — and **C19's rejection was right about what it tested**: applied to all three axes a
deadlift's `dv` is ~1 m/s of landing impulse, and spreading it smoothly wrecked the vertical
(48.7/41.8/73.1 cm against a shipped 5.2/6.6/5.2) and the ROM (78–116 cm against a 61 cm ceiling).
None of that is repaired. What is new is that nobody had separated the axes.

Why bench can take it: it has no landing, so its `dv` is velocity error rather
than an impulse; and its rep boundary already sits at lockout, where the bar is
horizontally still — 0.66 of the rep's own typical speed, against 0.44 at the
deadlift floor rest the pipeline already trusts. **`metrics.momentum_closure`'s
objection does not apply**, because it is about DETECTING an anchor from the raw
signal and nothing has to be detected: `_full_cycles` runs a smooth lift's window
turnaround to turnaround, so the segmenter has already placed it.

    lift        h rms          beats_null      improved   beat the null
    bench     1.81 → 1.30     2.46 → 2.82        6 of 7    6 of 7 → 7 of 7
    squat     3.19 → 3.41     1.40 → 1.36        6 of 10   8 of 10 → 8 of 10
    deadlift  3.11 → 5.84     0.64 → 0.32        0 of 9    0 of 9 → 0 of 9

**Bench goes from 6 of 7 captures beating the flat-line null to 7 of 7** —
`bench_spoto_95x5_2`, the only capture in the corpus that lost to drawing no
fore-aft motion at all, crosses at 1.81 — and four of seven land inside the 1 cm
spec. The vertical does not move, to 3e-15 cm on every capture of every lift, by
construction and by gate.

**Squat is refused because it is a WASH that hurts where the reconstruction
works**, which is a sharper reason than "it is worse". Six of ten captures
improve, but the median moves the wrong way and so does `beats_null`, because
the losses are bigger than the gains and they are not randomly placed: dropping
the miscounted single, the gain correlates with the baseline error at r = +0.78,
so it helps the worst captures and hurts the best — `squat_pause_140x4_1`, the
best squat in the corpus at 1.18 cm, goes to 2.18. That is what adding noise
looks like. Deadlift is refused outright at 0 of 9, C19's rejection reproducing.

**There is no gain constant, and TWO earlier claims of one are withdrawn.** A harness fitted
0.58, an artefact of an intercept in that harness. A leave-one-capture-out figure of 1.53 was
then quoted as the number to trust, and it is not: it came from choosing the weight by LOO on a
0–1.3 grid, and widening the grid to 1.5 moves it to 1.84, because the held-out median is not
monotonic in the weight across seven captures. **The weight is not identifiable from this
corpus** — a reason to leave it at 1 where C19 put it, not a reason to quote a held-out number.
The sweep does establish the result is not delicate: every weight from 0.5 to 1.5 leaves 7 of 7
beating the null at 1.30–1.68 cm, against 1.81 at weight 0. `analysis/90`.

**A quadratic detrend — the constraint EXISTS on deadlift, and the gain it
needs is unexplained.** Keeping the endpoints and adding curvature forces the
extra term to vanish at both, so the whole added freedom is one number:
`q(s) = p(s) − c₂(s²−s)`, and `c₂ = a·T²/2` is exactly a constant acceleration
error. Worth **2.39 → 1.25 cm** known per rep, 1.71 per set.

**P6 said the information was already spent and that was WRONG.** Its claim —
two still instants give two numbers and closure is the second — misreads the
algebra: a linear detrend of POSITION shifts VELOCITY by a constant, so it can
match one velocity condition, not two. Closure removes the MEAN of the two
velocity errors; their difference divided by T is `a` itself and is untouched.
Verified symbolically to 1e-16.

**A deadlift already has both instants**, because the bar rests on the floor
between reps, and `oracle.rest_observables` has been returning the quantity
since C28b — which used it to ZERO the error, i.e. the mean again. Dividing it
by the span instead:

    a_est vs the oracle a   Pearson +0.594 (p = 0.0011), Spearman +0.430
    raw                     3.10 → 8.23 cm     (3.9x too large, a disaster)
    fitted gain 0.173       3.10 → 2.42 cm
    LEAVE-ONE-CAPTURE-OUT   3.10 → 2.66 cm     better on 48% of reps
    oracle ceiling          3.10 → 1.88 cm

**It survives leave-one-out**, which is the standard C28's ladder failed, and
the held-out gains are 0.157–0.218 on eight of nine captures. The median
improves while the per-rep hit rate is a coin flip, so it helps bad reps more
than it hurts good ones.

**The gain of 0.173 is EXPLAINED and is the right number.** It is the
least-squares attenuation of a noisy predictor — `r·sd_o/sd_e` = 0.173 against a
measured OLS slope of 0.173, an identity, not a physical scaling. So it is the
statistically correct shrinkage, not a fudge, and `r² = 0.35` restates the
question as "what is the other 65% of `a_est`'s variance". Three answers, and the
third is the useful one:

  * **Not the rest anchors.** `rest_instants` is validated at |v| < 0.10 m/s,
    but measured against video at the 35 instants the corpus holds the bar's
    real speed there is a median 0.0168 m/s — 0.2× the signal.
  * **Not removable by excising the impact**, and the attempt inverts the
    suspicion: ring-excised scores r = +0.05 against the full interval's +0.59,
    pull-only +0.20. **Only the full interval brackets two instants where the
    true velocity is zero**, which is the entire validity of the measurement; a
    sub-interval ending at the impact mixes real motion with error and measures
    neither.
  * **The landing and the tilt covary.** The ring's own dv explains 47% of
    `a_est` (r = +0.68) and is itself correlated with the bump (r = +0.42),
    while explaining none of the residual (r = −0.02). A larger tilt inflates
    both, because the impulse is measured in the same tilted frame — so
    "constant acceleration plus impulse" is not a decomposition this data
    supports.

**AND IT IS NEAR ITS CEILING, which is set by the lift and not by the
estimator.** Decompose the post-closure error in `sin(kπs)`, the natural basis
for a function vanishing at both endpoints. A constant acceleration error is a
parabola, which is 99.9% the k = 1 mode, so the k = 1 share is the ceiling on
ANY correction carrying one number per rep. Median over 113 refereed reps:

    lift        k=1     k=2     k=3    k>=4 + rest
    bench      0.940   0.015   0.004     0.041
    squat      0.829   0.044   0.020     0.107
    deadlift   0.445   0.078   0.201     0.276

**On deadlift the parabola is only 44% of the error**, so the rest-ZUPT
estimator's r = 0.594 is not a weak estimator — it is close to what the model
allows. Its remaining 56% sits in higher modes, k = 3 most of all, which is what
a localised landing impulse looks like; that is the term `TASKS.md`'s B6 has
been chasing, now sized.

Two consequences. **Averaging the rest velocity does not help** — a 0.5 s window
moves sd by 1% and r by 0.02 where white noise would cut it by 5x, so the
residual is structure and not noise. And **the lifts are the wrong way round**:
bench is where a constant acceleration explains 94% of the error and where a raw
anchor is provably impossible, deadlift is where the anchor exists and the model
suits worst. That is the same physics twice — a bar that sets down gives you a
zero-velocity anchor AND the landing impulse that spoils the model, and you
cannot have one without the other. `analysis/88`.

*Four other sources were tested first and all fail (`analysis/85`): the pull
anchors, 4.6× too large on 9 of 9; rep-to-rep dispersion, blocked because a bump
identical on every rep is common-mode in rep phase; the turnaround, singular
because the bump's slope vanishes at phase 0.5 and the turnaround is mid-motion
by definition; and the opening hold, right size and uncorrelated per capture.
A mid-rep pause would have supplied it and **is ruled out — the capture must
never affect the set.***

**Correcting the per-rep non-closure (B3).** Reps genuinely do NOT start and end in the same
place — median horizontal miss **1.61 cm over 111 refereed reps**, only 33% inside the 1 cm
spec, 19–28% of the rep's own fore-aft excursion. Step 7 forces that to zero, and the forced
ramp injects ~0.9 cm rms, about half the typical 2.4 cm error. All of which sounds like a fix
waiting to happen, and it is not: **an oracle told the true non-closure exactly gains +0.15 cm
on bench, +0.33 on deadlift and LOSES 0.61 on squat — −0.18 cm corpus-wide, better on exactly
50% of reps.** The endpoint is not where the error lives; correcting it pivots the curve about
its start and leaves the middle, which is where P3 puts the error, untouched. Two further facts
close the route: 97–100% of what step 7 removes is integration drift (median 50–454 cm of it
against 1.4–1.8 cm of real motion), so the detrend must stay; and the reconstruction's own non-
closure carries no information about the true one (r = −0.13 to +0.08), so no estimator can be
built from it. `analysis/83`.

**Smoothing, as a way to improve accuracy.** 2.07 cm median horizontal error
against the video, unmoved by any method at any level. This is P3 restated from
the display side: the error is at rep frequency, so there is no high-frequency
component for a smoother to reach. Smoothing is free and it fixes nothing.

**Excluding the odd rep from the average.** It makes the average worse, because
the odd rep is usually a real rep. It ships as a **label**, never as a deletion.

**Raw gyro on watchOS.** `CMMotionManager.isGyroAvailable` returns false. Tried
on one motion manager and on two. There is no public-API route — **do not
re-propose this.**

**Tuning a segmentation rule on the upright ratio, offline.** `_upright_ratios`
reads `position`, which comes from step 5b, which is **fitted on the rep
windows** — so changing the segmentation changes the ratios the rule keys on. A
guard tuned against ratios measured under the old windows is tuned against
numbers that no longer exist once it fires. Found the hard way on 2026-08-24: a
separation guard that a corpus-wide table said would fix a third capture instead
took `squat_170x1_20260820` from 2 windows to 4 against a labelled 1. Measure
any such rule by running the pipeline, never from a precomputed table.

**Synthetic gates as evidence.** A 1 cm synthetic gate was passing only on
seed 0. Synthetic tests are unit tests now; a gate only counts if it runs on
real captures.

**Milestones.** Milestones 1–6 all passed and the project did not work. The
table is gone. A schedule that reports success while the artefact fails is worse
than no schedule.

---

## The open problems

**P1 — counting. REOPENED, and the mechanism is now known.** Five captures
miscount, in two distinct ways, and neither is the "long cadence gap" this used
to record — that hypothesis is **falsified**: the most irregular set in the
corpus (`squat_155x4_3`, last gap 1.68× the first) counts correctly, and every
failure is less irregular than a capture that passes.

  * **The cluster discards reps it has already identified.**
    `squat_140x4_1`, `squat_140x4_2` and `squat_pause_140x4_1` count 3, 2 and 3
    against 4. All four reps are present as lobes in each, and the upright
    ratio separates them from everything else by **ten times** (9.5–16.8 against
    0.7–1.3). `_upright` drops none of them and `peak_ratio` is not reached —
    `_similar_cluster` is what excludes them.
  * **A spurious PAIR outvotes a real single.** `squat_170x1_20260820` and
    `deadlift_210x1_20260815` give 2 windows for a labelled 1: the winning
    cluster is a mutually-similar pair from the setup, and the real rep is a
    cluster of one. `_similar_cluster`'s singleton rule exists for exactly this
    and never engages, because it guards a winning cluster of SIZE 1 and the
    winner here has size 2. `squat_170x1_20260820` fails twice over — its real
    rep scores an upright ratio of 0.63 against 8.3–23.4 for every other squat
    rep in the corpus, and that has no explanation.

**`segment._readmit` fixes the first mechanism and is on the branch `h34-segment-readmit`, not
on main.** It takes back any lobe whose upright ratio is at least the LOWEST the cluster already
accepted — the capture sets its own bar, so there is no threshold — guarded to clusters of three
or more, because with one or two members the cluster's worst member is its only member and re-
admitting against it is how the deadlift singles acquire extra windows. Measured over the 24
velocity-path captures: **19/24 correct before, 21/24 after, 32 of 34 captures bit-identical,
and nothing regresses.** It fixes `squat_140x4_1` and `squat_pause_140x4_1`; `squat_140x4_2` is
left, its cluster holding only two members.

The corpus-wide alternative — cutting the sorted ratios at their largest
multiplicative gap — reaches 22/24 and was **rejected as tuned**: its constant
has to land in a gap of [1.8, 2.2] between the captures it must fire on and
those it must not, a 22% margin. `analysis/82`. The remaining three miscounts
are left red rather than xfailed.

**P2 — the horizontal error against video. OPEN, and it is the project.**
Deadlift sits at `beats_null` 0.14–0.38 and a better referee did not rescue it,
so the fault is in the reconstruction. One bench capture,
`bench_spoto_95x5_1_20260806`, is the single capture to explain: a re-referee
moved its session-mate across the null and left this one at 0.89.

**P3 — the error sits at rep frequency, and it is now LOCATED.** See "any
constant error model" above for why no estimator of a constant pays off. What
2026-08-23 adds is *where in the rep the error is*, and it reframes every
proposed fix.

**It is a bulge in the middle.** Horizontal error against rep phase, rms cm,
start-aligned as `vs_truth` scores it — 0.00, 3.68, 3.53, 4.17, **4.96**, 4.92,
4.11, 3.38, 2.27 at phases 0 to 1. Peak at phase 0.56; **the endpoint carries
45% of the peak**. That is the whole reason H33's closure oracle gained nothing
— step 7 acts where the error is smallest.

**And the basis is not the blocker.** Best per-rep polynomial fitted against the
video, an oracle and therefore a ceiling:

    lift        ships   ord 0   ord 1   ord 2   ord 3   ord 4
    bench        2.10    1.05    0.98    0.34    0.22    0.17
    deadlift     3.09    1.68    1.47    1.10    0.93    0.55
    squat        2.58    1.87    1.78    0.77    0.67    0.58
    ALL          2.39    1.65    1.37    0.71    0.56    0.39

The jump is order 1 to order 2 — 1.37 to **0.71 cm, inside spec**. A bulge is
quadratic and step 7 fits a line, so the shape it cannot represent is exactly
the shape the error has. This does **not** contradict C19's rejected quadratic
detrend: C19's quadratic was constrained to CLOSE the rep, so it could not learn
the bulge. The missing ingredient was never the basis, it is an estimator for
the coefficient.

**On deadlift the bulge is a constant acceleration error**, and that is a prediction rather than a
fit: a constant `a` over a rep of duration T leaves a parabola of amplitude a·T²/8. Against rep
durations of 2.2–5.8 s the log-log slope comes out **+2.08 on deadlift** (Spearman +0.39, p = 0.014)
where T² predicts 2.00, at an implied 0.014 m/s² — inside the 0.011–0.070 P6 measured from
acceleration. Bench is intermediate (k = +1.26). **Squat does not fit at all** (k = −0.57, p = 0.35),
and squat is also where the closure oracle *hurts* and where the non-closure walks; three independent
analyses now say squat's horizontal error is a different animal, and nothing explains it.

This is why "it's common-mode" is not available as a defence: an error that
repeats with the rep is preserved perfectly by rep-to-rep comparison.

**P4 — there is almost no gyro bias to calibrate. CLOSED as a problem.** On a
watch lying on a table the residual gyro bias is 0.002 °/s and is not resolvable
above its own noise; attitude holds to 0.018° over 10 s; body-frame accel bias
is 0.0025 g. The on-wrist figures this problem was built on — 0.93–1.05 °/s —
are **the lifter's own slow wrist rotation**, which a 1–3 s hold cannot separate
from bias. A factor of ~500.

*A retraction worth keeping: the "2° attitude error" once inferred from a
0.035 g residual was wrong twice over. Wrong projection — a tilt θ leaks
g·sin θ horizontally but only g·(1−cos θ) vertically, so converting a vertical
residual with the horizontal formula needs 15.2°, not 2°. And wrong number — the
0.035 g predates an acceleration sign fix and reads 0.0005 g after it.*

**P5 — CLOSED.** Apple's residual gyro bias is both unobservable and negligible. What replaced it:
**attitude survives a working set.** Across seven captures with both holds, attitude error at a
still hold bounds at 0.05° opening and 0.14° closing, worst case 0.27°, over 39–56 s of loaded
lifting — while the logged gyro propagated alone drifts 0.35–1.49°. Core Motion's fusion is
winning, through the impacts rather than despite them. Read those as upper bounds and do **not**
read the change between them as degradation. Yaw is unconstrained by gravity and bounded only
indirectly, at 0.0–1.4° per set, which moves a point on a 10 cm excursion by 2.4 mm — under spec.

**P6 — the floor impact. HALF the horizontal story, not all of it.**

    interval class                    n   |dv_h| med   implied tilt
    deadlift, PULL only              15     0.144 m/s     0.34 deg
    deadlift, interval WITH impact   24     0.256         0.60
    bench, lifting                   59     0.031         0.13
    squat, lifting                   35     0.070         0.13

The impact roughly **doubles** the horizontal error and does not create it — a
deadlift pull with no impact in it already carries 2–3× bench's error. The other
half is **gravity leaking through attitude**: a third of a degree against the
bar's real 0.13–0.21 m/s² horizontal is a third of the signal, while the same
tilt is 100× smaller on the vertical. That is why one attitude error is fatal on
one axis and invisible on the other.

*And the pre-set pause cannot kill it, because it is already spent.* Two still
instants give two numbers, a line has two parameters, and step 7's closure
already consumes exactly that information. What the pause cannot give is the
SHAPE — a steady tilt and an impulse at the landing produce the same velocity at
the pause and different position curves.

**A standing tilt survives step 5b, and it is the live lead.** Mean horizontal
acceleration error over impact-free pull intervals is **negative on 9 of 9
captures, sign test p = 0.002**, across three sessions, 150–190 kg and both
camera sides. Step 5b removes a little under half of it and leaves 55% — a
residual of 0.011–0.070 m/s², median 0.040, i.e. 0.06–0.41°, median 0.23. That is
consistent with 5b fitting a RATE where this is an OFFSET. The pull error and
the landing error are **largely independent** (Spearman r = +0.06, p = 0.83,
n = 15), so they are two causes rather than one seen twice.

*The caveat that decides whether it is buildable:* only 15 intervals carry a
lockout dwell against 24 landings, so the second anchor exists on fewer than half
the reps. That licenses estimating a per-SET standing tilt and applying it to
every rep. It does not license a per-rep correction — and the per-set version
was built and lost (above).

---

## Two classes of lift: IMPACT and SMOOTH

The owner's framing, and it is sound. **Deadlift is an IMPACT lift — the bar is
dropped to the floor between reps. Bench and squat are SMOOTH.** Both run the
same nine steps; impact lifts need supplementary ones, and two steps' premises
break on impact:

- **Step 6** assumes `d` is rigid in body coordinates, which fails during strap
  ringing.
- **Step 7 is the real fault line.** Nearly adequate on smooth lifts; on impact
  lifts **no per-rep line beats the flat-line null on any deadlift**, whoever
  estimates it.

The sharpest statement of the split is `beats_null` against the video — bench 6
of 7, squat 9 of 10, deadlift 1 of 10, and that one a single, so every multi-rep
deadlift loses.

---

## The referee, and what it cannot do

**Track the moment a video is supplied, cache the path to CSV beside the
capture, render a review figure — and then LOOK at the figure.** The looking is
the half that matters. Six squat clips once fed travel figures of 0.2 to 24.7 cm
— for 65–70 cm squats — into comparisons behind coverage of 96–100% and healthy
residuals, because the tracker had locked onto gym furniture. **Every summary
statistic said fine.** Coverage and residual cannot see it; whole-clip travel
against the lift's own range of motion can.

Review figures are **not committed** as of 2026-08-23; they regenerate from the
cached CSVs in seconds and `analysis/tracking/` is gitignored. The protocol is
unchanged, only the storage.

**Two costs of reading the cache, both real.** The CSV carries per-frame arrays and scalars but
**not** the tracker's own diagnostics, and a cached read does not run `vtrack.validate`, so its per-
capture warnings do not fire. Use `resolve_path(use_cache=False)` or `run.py --track --force` after
any change under `src/vtrack/` — a cached path is only valid for the tracker code that produced it.

**Every length in the detector is in FRAME units, not pixels.** `detect.REF_H_PX` is 640 and
each scale is multiplied by `h / 640`, so the same sticker gets the same treatment at any
resolution. H48 converted the *geometry* and left the *detector* behind, which is the whole of
the 720p failure: a size-7 top-hat does not respond to a blob twice the size, so it found **1
of 8** stickers where size 13–15 find 10 across all 8 octants, and the seed fit its lattice to
rack clutter 85 px off the hub. Four hypotheses about ring selection, tolerances and merit
came to nothing because the stickers were never in the candidate set. A bit-identical no-op on
360×640.

**THE TRACKER FITS A CONIC ON AT LEAST FIVE MARKERS, AND REFUSES THE FRAME BELOW THAT (H54).** A
conic has five degrees of freedom, and a plate seen off-axis projects to an ellipse. The old
floor was THREE, inherited from a symmetry-free fallback, and a circle through three points fits
EXACTLY — the radius is then set by centroid noise with nothing to contradict it, which is how
`squat_ssb_120x4_2` inflated 127 -> 155 px through a rep behind 100% coverage. A second gate
holds the DIAMETER within 10% of the lock, against real within-clip variation of ~5%; the old
band was 0.75-1.33x and fell back to the previous centre instead of refusing. `_fit_ellipse`
already existed with NO CALLERS and was BROKEN — its semi-axis formula could not return for any
real ellipse — so wiring it in meant fixing it first.

**The symmetry-free 3-sticker model is RETIRED, and it was doing active harm.** It existed
for the 2026-08-03 benches; those are gone and every plate now carries eight markers. Its
gate was `slots >= 7`, so a plate showing 7 of 8 screened at SIX on the two-start pass and
was handed to a model with no spacing prior at all — that is how both clips with a ruined
rep got there. After the change all 34 clips track on the lattice with ZERO rep-count
mismatches, zero implausible and residuals 0.29-1.95 px, and the three previously withheld
tracks are committed.

**SMOOTHING THE VIDEO PATH DOES NOT FIX THE FORE-AFT SIGN (H55b).** `condition.py` has smoothed
since H30 (Savitzky-Golay, 0.167 s, order 2, on by default). Widening that to 0.333, 0.500 and
0.833 s changes NO capture's camera-side sign verdict — deadlift 8/9, back squat 6/8, SSB 0/3 at
every window. The sign is not a noise problem. What IS systematic is the SSB grip: all three SSB
sets are wrong at dot(into-screen, truth) of -0.951/-0.954/-0.949, near-identical, against
+0.34…+0.49 for the six back squats that are right. Flipping SSB alone gives squat 9 of 11; n=3,
not shipped. H54 also took DEADLIFT from 6/8 to 8/9, the only miss left being the strapped
capture.

**JITTER IN THE TRACKED PATHS IS 0.038 cm RMS CONDITIONED (0.071 raw), ~10x INSIDE SPEC, and the
conic did not cause it (H56).** Across 38 captures comparable either side of the conic the median
change is 0.000 cm — the pre-conic code already ran a free circle fit on the same frames. Only 46 of
64,024 conditioned frames exceed 1 cm and they sit in two captures. Jitter tracks the marker SET
CHANGING, not the count: constant inside a run of fixed `n_markers` and 2.6x larger where it
changes. **The >1 cm tail is the multi-start MERGE**, which overwrites the true track on any frame
where a decoy sees one more sticker and has no continuity check; on the two worst clips alien starts
supply 100% of the teleports. Not fixed.

**Known limits.** No per-frame perspective scale: one scale for the whole clip,
because the centre comes from a lattice fit at a held radius, so apparent size is
not independently measured. The predecessor applied one and measured it at
0.6–1.4 cm on deadlift. Most footage is **360×640 at 30 fps**, which is the
binding constraint on everything sub-centimetre — it is why the endcap tilt
estimate misses spec by 2–3×. Six captures from 2026-08-24/25 are **720×1280**
and track at that resolution natively. Bench and squat are filmed from the **right** while the watch is on the
**left** wrist, so the referee watches the opposite end of the bar from the
sensor; deadlift is the only lift where they agree.

**`pipeline.find_video` returns `None` for captures whose `.mov` is off disk.**
All of them still score, because the tracked path is cached and committed — so
anything iterating the corpus should pair through `data_v2/tracked/`, not
through the video.

---

## The one measured constant you should not re-fit

`correct.WRIST_OFFSET_M`, tape-measured 2026-08-06 — watch-face centre to bar
centre, in watch body axes:

    squat            5 cm toward the crown, 4 cm UP OUT of the case    |d| = 6.4 cm
    bench, deadlift  9 cm toward the crown, 3 cm DOWN INTO the case    |d| = 9.5 cm

`apply_offset` computes `p_bar = p_watch − R(t)·d`, so **its `d` points BAR→WATCH
and is the negative of what the tape reads from the watch.** A sign error here is
invisible: it produces a plausible curve of the right size pointing the wrong
way.
