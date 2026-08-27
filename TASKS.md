# Tasks

**What is open right now, and nothing else.** Working state of the pipeline
rebuild started 2026-07-28, after milestones 1–6 all passed on synthetic data
while the pipeline failed in the gym by two orders of magnitude.

Deliberately not here:

- `CLAUDE.md` — the protocols. Read it first; it is binding.
- `FINDINGS.md` — what works and what does not, one entry per mechanism, and
  the problems P1–P6. **An item below that cites a problem is pointing there.**
- `analysis/README.md` — the measurements and plots behind each finding.
- `src/README.md` — the video referee in depth.

*Cut back on 2026-08-22, when this file held 57 completed task entries alongside
the open ones. Those entries and the old To-do list were retired with the
chronological record on 2026-08-23; `git show fa7588d:FINDINGS.md` has them, and
what they established is in `FINDINGS.md` as verdicts.*

---

## Red in the suite

**Three captures miscount.** Was five until 2026-08-23, when
`segment._readmit` fixed two on the branch `h34-segment-readmit` — **not yet on
main, awaiting the owner**. The rows below are the state ON MAIN; with the
branch applied, `squat_140x4_1` and `squat_pause_140x4_1` count 4/4. Left RED rather than registered in `WRONG_REP_COUNT`, per
F1's precedent: they are the finding, and burying them under an expected-failure
mark is how the previous ones stayed invisible.

| capture | windows | labelled | shape |
|---|---|---|---|
| `deadlift_210x1_20260815` | 2 | 1 | a spurious PAIR outvotes the real single |
| `squat_170x1_20260820` | 2 | 1 | same — and its real rep scores upright 0.63 against 8.3–23.4 corpus-wide, which has no explanation |
| `squat_140x4_1_20260813` | 3 | 4 | `_similar_cluster` discards a rep it identified — **fixed on the branch** |
| `squat_140x4_2_20260813` | 2 | 4 | same, two of them; the branch abstains, its cluster holding only 2 members |
| `squat_pause_140x4_1_20260820` | 3 | 4 | same — **fixed on the branch** |

The video counts the 2026-08-13 and 2026-08-15 cases correctly, so the labels
are right and the segmenter is wrong.

**The "long cadence gap" shape in the table above is FALSIFIED (2026-08-23).**
The most irregular cadence in the corpus belongs to a capture that counts
correctly, and every failure is *less* irregular than something that passes. The
real mechanisms are two, both in `_similar_cluster`: it discards reps its own
fourth discriminator separates by 10×, and on a single a spurious mutually-
similar PAIR outvotes the real rep before the singleton rule is consulted. See
`FINDINGS.md` P1 and `analysis/82`.

**`test_every_clip_that_can_be_tracked_has_a_cached_csv` is RED for
`deadlift_180x3_20260825`, and the two tracker gates are in genuine conflict on
it.** It tracks 3/3 reps at 55.6 cm — correct, and a huge improvement on the
15.1 cm of clutter it read before the scale fix — but `condition.condemned`
flags 17 frames (2.4%) implying motion faster than free fall, the lockout streak
its review figure shows. Caching it would turn
`test_nothing_in_the_corpus_is_condemned` red instead, and a cached read never
re-runs `validate`, so the D2 hazard applies. **Left uncached and left RED
rather than added to that test's `allowed` set**, per the F1 precedent above:
the conflict is the finding. Resolving it means fixing the lockout instability,
not choosing which gate to silence.

**`deadlift_170x4_3_20260808` rep 4 spans 67.5 cm against a 40–61 band** while
counting 4/4 — extent wrong without a miscount. It is a reconstruction defect
surfacing in a segmentation gate, the mechanism is not established, and it is
the last entry in `KNOWN_ROM_FAILURES`.

## Defects recorded and not fixed

- **JITTER IS MEASURED AND IT IS SMALL — the conic did not cause it (H56).**
  Deviation from a 0.25 s local quadratic, over all 41 cached CSVs: raw rms
  median **0.071 cm**, conditioned **0.038 cm**, so `condition.py` already
  removes ~43%. **46 of 64,024 conditioned frames (0.072%) exceed 1 cm**, and
  they belong to just two captures. Per lift the raw rms is bench 0.045, squat
  0.061, deadlift 0.076, SSB 0.090 — SSB is noisiest but still ~10x inside the
  1 cm spec, so this is NOT a squat/SSB problem.

  **The conic is exonerated**: across 38 captures comparable either side of
  `03a3074` the median change in rms is **0.000 cm**. It improved four
  (`squat_180x1` -0.907) and worsened exactly one. The reason is that the
  pre-conic code already ran a free 3-dof circle fit on the same frames — H54
  replaced a free fit with a freer one, not a constrained one with a free one.

- **THE >1 cm TAIL IS THE MULTI-START MERGE, and it has no continuity check.**
  `_track_from` merges tracks with
  `if out[f] is None or len(st["slots"]) > len(out[f]["slots"])`, so a decoy
  track overwrites the true one on any single frame where it happens to see one
  more sticker. Instrumented per-frame provenance: on `deadlift_180x3` the
  dominant start supplies 666 of 704 frames and **all 7 frames that jump +19 cm
  come from two other starts**; on `squat_170x1_20260813` all 7 frames that jump
  -28.9 cm come from one alien start. Looked at the video: on those frames the
  fitted circle has jumped onto the rack or the lifter's body, 1.4-2.0 x r_lock
  away, claiming 6-8 "slots" of background clutter along the rack uprights.
  `MAX_STEP_R` cannot help — it lives INSIDE one track while the splice happens
  BETWEEN tracks — and `_start_ok` cannot either, because a static background
  constellation passes a 6-frame verification perfectly. NOT FIXED.

- **`deadlift_160x5_2_20260815` is the one clip the conic made worse**, rms
  0.223 -> 0.401, and the mechanism is a wobbling radius `DIAMETER_TOL` cannot
  see: it is an absolute band around `r_lock`, not a RATE limit, so a
  frame-to-frame |dr| of 5.6 px p99 rides inside the +/-11 px band. Among frames
  where the marker set did not change, jitter is 0.014 cm at |dr| < 0.1 px and
  0.272 cm at |dr| > 1 px — 19x. A rate limit on the diameter is the obvious
  next move and is NOT implemented.

- **Jitter tracks the marker SET CHANGING, not the marker COUNT.** Inside runs
  of constant `n_markers` it is 0.008-0.05 cm and essentially the same at 8, 7
  and 6 markers; on frames where the count changes it is 1.2-13x larger (median
  2.6x) on all 41 captures. Lag-1 autocorrelation of the residual is NEGATIVE
  (-0.19 to -0.42), so it is an independent per-frame kick from re-solving the
  centre with no temporal filter, not a persistent step. The control:
  `squat_pause_140x4_1` holds 8 markers nearly throughout and jitters
  0.019 cm rms, an order of magnitude below the corpus median.

- **Four clips decode with DUPLICATED frames**, because the container's
  `r_frame_rate` disagrees with `avg_frame_rate` (all really ~30 fps):
  `squat_155x4_3` nominal 150 (58% of consecutive raw values exactly equal),
  `squat_135x4_1` nominal 100 (58%), `squat_ssb_110x4_1` and `squat_ssb_130x4_3`
  nominal 66.7 (42%). Timing is unaffected because `summarise` uses the same
  nominal fps, so nothing shifts — it costs 2-5x the tracking time and leaves a
  staircase that savgol ripples (~0.015 cm). NOT FIXED.

- **`condition.MAX_RESID_CM` is resolution-dependent.** Reading the residual in
  cm means `deadlift_180x3` (m_per_px 0.0012) runs a 3-5 px fit error through
  its first two reps and reads only 0.36-0.60 cm, far under the 2.0 cm cut.
  Corpus-wide that cut fires on 9 frames total.


- **MORE SMOOTHING DOES NOT FIX THE SIGN, and smoothing after tracking was
  already ON (H55b).** `condition.py` has smoothed since H30 — Savitzky-Golay,
  `SMOOTH_S = 0.167 s` (5 frames at 30 fps), order 2, on by default. Sweeping
  that window to 0.333, 0.500 and 0.833 s — five times wider — and re-running
  the camera-side sign check on the cached raw columns changes **no capture's
  verdict at any window**: deadlift 8/9, back squat 6/8, SSB 0/3, identical
  throughout. The sign is not a noise problem.

- **THE SSB GRIP REVERSES THE SIGN, and it is the one systematic part of
  squat's failure that is left.** Re-measured on the H54 tracks, squat is 6 of
  11 and the failures split cleanly by grip:

    | variant | dot(into-screen, the camera's truth) | verdict |
    |---|---|---|
    | back squat, 6 of 8 | +0.34 … +0.49 | correct |
    | back squat, 2 of 8 | -0.316, -0.370 | wrong |
    | **SSB, 3 of 3** | **-0.951, -0.954, -0.949** | **all wrong** |

  All three SSB sets are wrong in the SAME direction at near-identical
  magnitude, which is a systematic offset rather than scatter, and the owner
  predicted it: an SSB's handles rotate the wrist about the forearm relative to
  a back squat. **Flipping SSB alone would take squat 6 of 11 to 9 of 11.** NOT
  SHIPPED — the owner asked for an investigation and for smoothing, not another
  sign change, and it is still n=3. It is their call.

  The two remaining BACK-squat failures are a different thing: -0.32 and -0.37
  against +0.34 … +0.49 for the other six, which is the between-set wrist
  scatter already recorded (circular consistency 0.22-0.33 on squat).

- **H54 IMPROVED THE SIGN FOR FREE, on deadlift.** Re-measured, deadlift is
  **8 of 9** against 6 of 8 before, and the long-standing `deadlift_160x5_2`
  miss is gone. The only disagreement left is `deadlift_160x6_1`, the STRAPPED
  capture, which should referee nothing.


- **FIXED (H54): both bad clips are repaired, and the whole corpus now tracks
  on the 8-fold lattice.** The owner's instruction — fit a conic on at least
  five markers, refuse below that, and gate the diameter against drastic change
  — plus retiring the symmetry-free fallback, which no plate in the corpus needs
  any more.

    | clip | was | now |
    |---|---|---|
    | `squat_ssb_120x4_2` | 3-sticker, rep 3 a scribble | 8-sticker, 4/4, reps 72-77 cm |
    | `bench_pause_105x2` | 3-sticker, 3/2 reps, CONDEMNED | 8-sticker, 2/2, 33.0 cm |
    | `deadlift_180x3` | CONDEMNED, 17 over-speed frames | 8-sticker, 3/3, uncondemned |

  **All 34 clips: 8-sticker layout, zero rep-count mismatches, zero implausible,
  residuals 0.29-1.95 px.** Every previously withheld track is now committed and
  every gate that was red for the tracker is green, including
  `test_nothing_in_the_corpus_is_condemned` and
  `test_every_clip_that_can_be_tracked_has_a_cached_csv`.

  On `bench_pause_105x2` the water-bottle pass at t=12 s and the post-set
  teardown at t=44 s are now REFUSED rather than fitted — visible as gaps in the
  review figure. That is the intended behaviour: a refused frame is a gap
  `condition.py` can see, a fitted one is a lie nothing downstream can detect.

- **SEVEN CACHED TRACKS ARE STALE AND CANNOT BE REFRESHED.** `data_v2/tracked/`
  holds 41 CSVs against 34 clips on disk, so seven were produced by tracker code
  that no longer exists and cannot be re-run — the two lost 2026-08-06 squats and
  five older captures whose `.mov` went before that. They are the only record of
  those captures, so they must not be deleted; they are also not comparable with
  the 34 re-tracked ones. Anything quoting a corpus-wide median should say which
  set it used.

- **MARKER LOCALITY WAS BUILT AND REJECTED: it moves nothing (H53).** The owner
  asked for it — *"once you have a plate found in the next frames prioritise the
  search close to the pixel locations of the markers you have"* — against a
  diagnosis of `squat_ssb_120x4_2` rep 3 as a cap brim revealing a reflective
  sticker. Implemented in `_step`'s slot dedup two ways: prefer the candidate
  nearest where that slot sat last frame (previous positions motion-compensated
  by the predicted displacement, so the gate covers stray rather than travel),
  and REFUSE a lone candidate that is far from it.

  **No summary statistic moves.** Each mechanism was measured separately across
  the same six clips — prefer-nearest alone, then the veto alone — and travel,
  fore-aft, rep count and coverage are identical on all six either way, with one
  residual going 1.21 -> 1.22 px. The per-frame path does move, but negligibly:
  median 0.000-0.002 cm and a worst case of 0.70 cm against a 1 cm spec. *The
  two COMBINED were measured on one clip only, `squat_ssb_120x4_2` — the clip
  they were built for, also unchanged — because that run was interrupted. If
  anyone revives this, that is the gap.*

  Instrumented on `squat_ssb_120x4_2` the prior is far from idle — it changes
  **34,326 of 72,087 contested slot choices**. It changes the choices and not
  the answer, because `_fit_centre_lattice` takes a MEDIAN over per-sticker
  centre estimates and absorbs a displaced point. The locality prior is
  redundant with a robustness mechanism the tracker already has, which is the
  finding worth keeping.

  **And it could not have fixed rep 3 anyway — but the reason is NOT the one
  first recorded here, and the owner's objection is what found it.** This entry
  said the failure was occlusion starving the frame of markers. The owner:
  *"the black bar only occludes one of the markers, thus 7 should still be
  available"*. They are right, and measured they are right — brute-forcing the
  ring at the locked radius finds **8, 9 and 10 detections** on the true sticker
  circle in the very frames the tracker reports 3. The markers are visible and
  DETECTED throughout. Occlusion is withdrawn.


- **THE TWO BAD SETS, DIAGNOSED PER FRAME (`analysis/96_bad_sets.png`).** Both
  fail by MARKER STARVATION, and in both the whole-clip statistics are healthy
  while the figure is not.

  `squat_ssb_120x4_2` — `n_markers` holds at 7, decays to 5-6, then **collapses
  to 3 for a sustained window at t = 32-38 s**, which is rep 3. Residual goes
  1-2 px to 13 px and the frame-to-frame speed touches the 5 m/s limit. Three
  markers cannot determine an 8-fold lattice, so the centre wanders and the path
  teleports; the rep bottoms at 20 cm instead of 0 because the bar was lost on
  the way down. Reps 1, 2 and 4 are genuine (73/80/75 cm). 1048 of 1742 frames
  carry fewer than 7 markers. The frame at t = 34.5 s shows why: the rack upright
  runs vertically beside the plate and a dark obstruction crosses the top of the
  frame — the owner's blocked frame top.

  `bench_pause_105x2` — **the water-bottle explanation is WRONG and is
  withdrawn.** The pass at t = 12 s costs a handful of frames and the tracker
  survives it. The clip dies at **t = 35-45 s**, where markers fall to 0-4,
  residuals reach 16 px and speed exceeds 5 m/s; 94 rejected frames sit almost
  entirely in that window. The frame at t = 38.5 s shows the reason: **the set is
  over.** The bar is re-racked, the lifter is sitting up, and the plate fills the
  frame at an oblique close angle. The two real reps (t = 24-34) track fine. So
  the defect is that the clip contains post-set teardown and the tracker has no
  notion of where the set ends — it invents a third rep out of the re-rack.


- **THE 36 CACHED TRACKS ARE STALE AS OF H48 (2026-08-25) AND MUST BE
  RE-TRACKED.** `src/vtrack/` now works in PLATE UNITS, so every cached CSV was
  produced by different code. Measured on two captures: bit-identical where the
  plate radius equals the 86.6 px reference (`deadlift_200x1`, max per-sample
  difference 0.000 cm), and shifted by a median 0.016 cm / max 0.240 cm at the
  smallest radius in the corpus (`squat_180x1`, r = 73.7). That is far inside
  the referee's own ~3 cm lockout wander, so no conclusion moves — but the CSVs
  are stale by the repo's own rule and nothing was committed.

- **720p IS FIXED: THE DETECTOR WAS IN RAW PIXELS.** H48 converted the
  GEOMETRY to plate units and left the DETECTOR behind — `size=7`,
  `merge_px=3.0`, `r_in/r_out=2.0/5.5`, subpixel `r=2`, all calibrated on
  h=640. A sticker spans twice the pixels at 720x1280 and a size-7 white
  top-hat does not respond to it. Measured on `squat_ssb_110x4_1` frame 784,
  on the TRUE sticker ring about the TRUE centre:

    | kernel | detections on the ring | octants |
    |---|---|---|
    | 7 (shipped) | **1** | 1 |
    | 11 | 8 | 7 |
    | 13-15 | 10 | 8 |

  One sticker of eight, so the seed fit its lattice to rack clutter and locked
  a 260 px circle **85 px off the hub**. That is why seven hypotheses about
  ring selection, tolerances, merit, `LATTICE_AGREE_PX`, kernel size alone, a
  per-resolution constant and camber all came to nothing — the stickers were
  never in the candidate set to be chosen from. **Found by LOOKING at a zoom
  around the verified centre**, where the stickers are plainly visible with not
  one detection on any of them; every measurement made around the seed's own
  centre was measuring 85 px of background.

  `detect.REF_H_PX = 640` and every length scales by `h / 640`. The corpus is
  30 clips at 360x640 and 6 at 720x1280, so this is **bit-identical on every
  360p capture** (gated on real frames) and doubles on the new ones. Gated both
  ways in `tests/test_vtrack.py`; the 2x gate scores the sticker ring by
  `geom.symmetry8` — the owner's even-spacing point — which locates the plate
  to 0.8-3.3 px where octant coverage alone wanders the frame width.

  **Result on the six 720p clips**, each figure LOOKED at:

    | clip | res | reps | travel | verdict |
    |---|---|---|---|---|
    | `squat_135x4_1` | 576 | 4/4 | 77.4 | CLEAN — committed |
    | `squat_145x4_2_l` | 576 | 4/4 | 82.6 | CLEAN — committed |
    | `squat_155x4_3` | 576 | 4/4 | 73.2 | CLEAN — committed |
    | `squat_ssb_110x4_1` | 576 | 4/4 | 80.4 | CLEAN — committed |
    | `squat_ssb_130x4_3` | 576 | 4/4 | 75.7 | CLEAN — committed |
    | `deadlift_160x6_20260825` | 720 | 6/6 | 55.7 | CLEAN — committed |
    | `deadlift_180x3` | 720 | 3/3 | 55.6 | vertical right, **CONDEMNED** |
    | `squat_ssb_120x4_2` | 576 | 4/4 | 80.4 | rep 3 is a scribble — withheld |
    | `bench_pause_105x2` | 576 | 3/2 | 49.1 | **CONDEMNED** — withheld |

  **Rewritten after the 2026-08-26 recovery re-tracked seven of these at
  576x1024.** Five squats that were broken or withheld are now clean and
  committed, including all three SSB sets bar one — so the SSB grip experiment
  for squat's fore-aft sign is available after all. Two remain bad, and neither
  is a resolution problem: `bench_pause_105x2` is CONDEMNED at 2.9% over-speed
  frames and is the water-bottle occlusion clip, and `squat_ssb_120x4_2` reads
  4/4 reps at 100% coverage and 0.88 px residual while its **rep 3 is a
  scribble of teleports** — one over-speed frame survives conditioning, and
  whole-clip statistics hide it completely. That clip is the one with the
  blocked frame top.

  An earlier reading of this table called
  `deadlift_180x3` clean on the strength of its 3/3 reps and 55.6 cm of travel;
  `condition.condemned` disagrees — 17 frames (2.4%) imply motion faster than
  free fall, the lockout streak visible in its figure — and the gate is right.
  `squat_ssb_130x4_3` leaves 11 over-speed frames after conditioning. Both are
  hugely better than the 15.1 cm and 50.9 cm of nonsense they produced before,
  and neither is good enough to cache.

  So the scale fix is established and `deadlift_180x3`'s own entry is closed by
  it — the cause was scale blindness, not a second problem — but its remaining
  lockout instability is a separate, still-open defect.

- **`squat_ssb_120x4_2_20260824` IS STILL BROKEN AFTER THE SCALE FIX.** Height
  oscillates 5-50 cm with no squat structure, the path is a scribble of
  teleports, and the per-rep panels are straight diagonals — the tracker is
  jumping between two objects. It reports **coverage 95.4% and residual
  1.39 px**, so once again every summary statistic says fine and only the
  figure and the 5-vs-4 rep count disagree. This is the clip the owner says has
  **a portion of the top of the frame blocked**, which is now the only
  untested explanation left standing for it. Its CSV is written but **NOT
  committed**, deliberately.

- **`src/README.md`'s rim-layout table (~line 388) DOCUMENTS A DELETED
  TRACKER**, and it actively misleads. Its `3 stickers` / `5+ stickers` rows,
  `ellipse_candidates`, `_reacquire_conic` and the C26/C27 discussion around
  them all describe `markers.py`, deleted on 2026-08-19 (H21). None of those
  functions exists in `src/vtrack/`. Found 2026-08-25 the hard way: the entry
  above was written asserting `vtrack` had a conic path because that table says
  so. `CLAUDE.md` points at `src/README.md` as the file that "covers the video
  referee in depth", so a reader has every reason to trust it.

- **`bench_pause_105x2_20260824` has a person walking through frame** with a
  water bottle at t=12 s, occluding the plate entirely. The owner's position is
  that an occlusion this brief should not break a clip. **Its `.mov` was removed
  from `data_v2/video/` at ~14:30 on 2026-08-26**, so it could not be re-tracked
  under the scale fix and its status is unknown.

- **TWO CLIPS ARE PERMANENTLY LOST: `squat_pause_140x4_2_20260806` and
  `squat_pause_140x4_3_20260806`.** Nine `.mov` files were deleted from
  `data_v2/video/` by accident on 2026-08-26; the owner recovered seven. These
  two were not recovered and `data_v2/video/*` is gitignored, so nothing in the
  repo ever held a copy. **Their committed 360x640 tracks in `data_v2/tracked/`
  are now the ONLY record of them** — they still referee reps and vertical from
  cache, they can never be re-tracked, and deleting those two CSVs destroys the
  captures outright. Both are squats under review for the fore-aft sign, which
  is the open problem most likely to want a re-track.

- **THE CORPUS NOW HOLDS THREE VIDEO RESOLUTIONS**, and the recovered clips are
  not the resolution they were. The seven recovered files came back at
  **576x1024** — not the 720x1280 the four 2026-08-24/25 clips were, and not the
  360x640 that `squat_135x4_1`, `squat_145x4_2` and `squat_155x4_3` originally
  were. So the corpus is 20 clips at 360x640, 7 at 576x1024 and 2 at 720x1280,
  and everything was re-tracked at its own scale. H50's frame-unit detector
  absorbed the third resolution with **no new constant** (scale 1.6, kernel 11).

  **Cross-resolution agreement is the strongest evidence the fix is real**:
  `squat_ssb_110x4_1` reads 80.4 cm travel / 48.2 cm fore-aft at 576x1024
  against 80.7 / 48.7 at 720x1280 — the same clip, two resolutions, 0.3 and
  0.5 cm apart. `squat_145x4_2`'s plate radius went 81.3 px at 360p to 130.2 px
  at 576x1024, a ratio of 1.602 against a resolution ratio of 1.600.

- **THE `l`/`r` FILENAME CONVENTION BREAKS `pipeline.find_video`, SILENTLY.**
  First real use of H45's convention: the owner renamed the left-filmed squat to
  `squat_145x4_2_20260817_l.mov`. `camera_side` reads it correctly, but pairing
  does not — `find_video` matches with
  `capture_stem.startswith(video_stem)`, and
  `squat_145x4_2_20260817_111625` does not start with
  `squat_145x4_2_20260817_l`. It returns **None**, so that capture referees
  nothing and says nothing about it. `tests/test_real_data.py`'s B4 gate builds
  the same path by hand and `continue`s on a miss, so it silently drops the
  capture too. **The convention is only half-implemented**: it is read where the
  video is already known and ignored where the video must be found. Fixing
  `find_video` needs a branch per the module table; the gate does not.

- **THE SEVEN 2026-08-24/25 CAPTURES ARE TRACKED AND FIVE OF THEM ARE JUNK.**
  Their CSVs are written into `data_v2/tracked/` but **deliberately NOT
  committed**, pending the owner, because a cached read does not run
  `vtrack.validate` — committing a bad track silences its own warning for the
  life of the repo.

  | capture | verdict |
  |---|---|
  | `bench_90x4_20260824` | GOOD — 98.4%, 32.7 cm, 4/4 reps (it is 360p) |
  | `deadlift_160x6_20260825` | GOOD — 100%, 55.7 cm, 6/6 reps |
  | `deadlift_180x3_20260825` | GOOD — 98.6%, 55.6 cm, 3/3 reps |
  | `squat_ssb_110x4_1_20260824` | GOOD — 100%, 80.7 cm, 4/4 reps |
  | `squat_ssb_130x4_3_20260824` | PARTIAL — vertical right, fore-aft teleports |
  | `squat_ssb_120x4_2_20260824` | **BAD AND SILENT** — see above |
  | `bench_pause_105x2_20260824` | unknown — video removed 2026-08-26 |

  **Rewritten 2026-08-26**: the five junk tracks were the raw-pixel detector,
  not the captures. One SSB squat is clean and a second is usable vertically,
  so the natural experiment on grip — the live hypothesis for squat's
  unrecoverable fore-aft sign — is now partly available after all. The
  remaining bad one is `120x4_2`, the clip with the blocked frame top.

- **`vtrack.validate` does not gate FORE-AFT excursion, and one capture proves
  it should.** `squat_ssb_120x4_2` passes every check — 100% coverage, 1.58 px
  residual, 4 of 4 reps — with **163.4 cm of whole-clip fore-aft on a squat**.
  It is the D2 failure the `implausible` flag exists to catch, arriving through
  the one quantity nothing looks at.

  **Travel is the wrong thing to tighten**: `implausible` uses `VERTICAL_ROM_M`
  as a FLOOR and must, because whole-clip travel legitimately includes the
  walkout — good squats reach 70.2-81.2 cm against a 45-76 cm rep ROM, so a
  ceiling would fire on `squat_145x4_2`. **Fore-aft separates cleanly where
  travel cannot**: every straight-bar squat in the corpus sits at 42.1-55.1 cm
  (median 51.7), and the two SSB tracks that produced a number are 149.6 and
  163.4 — 2.7x the worst good one, with nothing in the gap. A `FORE_AFT_MAX_M`
  per lift, measured the way `VERTICAL_ROM_M` was, would have caught this.
- **A NEW CAPTURE'S NAME COLLIDES WITH AN OLD ONE'S PREFIX, and a gate now
  scores the wrong capture.** `deadlift_160x6_20260825` (2026-08-25, one set, no
  index) sorts BEFORE `deadlift_160x6_2_20260804` and matches the prefix
  `deadlift_160x6_2`, so `test_the_three_deadlifts_H8_and_H9_were_built_for`
  silently scores the 2026-08-25 capture in place of the 2026-08-04 one it was
  written for, and fails. Found 2026-08-25 (H47).

  The mechanism is `next(p for p in CAPTURES if p.stem.startswith(stem))`, and
  the same `startswith` idiom is used in `WRONG_REP_COUNT`,
  `KNOWN_ROM_FAILURES`, `CAMERA_SIDE_EXCEPTIONS` and the B4 gate's exception
  tuples. **An unindexed capture name is a prefix of every indexed one that
  shares its weight and reps**, so this will happen again. Either index every
  capture (`_1` even when there is only one set) or match on the date-stripped
  stem rather than a prefix.


- **Two 2026-08-13 spoto benches do not track** — 94.1 and 72.2 cm of whole-clip
  travel on a bench press. A footage problem, not a code one. `vtrack.IMPLAUSIBLE_MULT`
  is the two-sided flag that now catches them (H16).
- **`deadlift_170x4_3` is scored through a 22.8% clock drift** — a
  landing-to-impact fit with slope 0.7715 and a 216 ms residual — and **nothing
  gates on `drift_pct` or `rms_ms`.** Found by G3.
- **`capture.sync` and `metrics.bench_sync` return `fit["offset"]` with opposite
  signs.** Safe as long as nobody compares them, silently wrong the moment
  somebody does. Found by G3.
- **`capture.fore_aft_flags` has no caller anywhere** — not in `src/`, not in
  `run.py`, not in a test. So `FORE_AFT_ACCEL_MAX` is never evaluated against
  anything: a bound nothing checks is not a gate. The function is sound, it is
  simply not wired up. Wiring it in would start flagging reps, which is a
  decision rather than a tidy-up. Found by H28.
- **`capture.find_plate`, `sticker_plate_diameter` and `STICKER_PLATE_DIAMETER_M`
  have had no caller since `markers.py` was deleted** (H21). Recorded as
  orphaned rather than removed, since nothing can score with them.
- **P1 says squat's phase is unverified; G2 says the bottom dwell verifies it.**
  `metrics.pause_landmark` agrees with the IMU to 0.003–0.083 of a rep on all
  seven multi-rep bench and squat captures, which reads like the anchor P1 says
  squat lacks. One of the two is stale. **Reconcile before quoting either.**

## Decisions for the owner

- **SQUAT'S FORE-AFT DIRECTION IS UNRESOLVED, and it is the live question.**
  The shipped constant agrees with the video on 5 of 10 squats — chance — so a
  squat path may render MIRRORED. The five it gets wrong are named in
  `test_the_fore_aft_SIGN_agrees_with_the_video_B4_closed`; deleting that tuple
  is the test that this is solved.

  **WHY NO WRIST CONVENTION CAN WORK, measured 2026-08-25 and the reason to stop
  proposing one.** The azimuth of every watch axis from the lifter's own
  ANTERIOR, as circular consistency R (1 = every set agrees, 0 = scattered):

    | axis | squat | bench |
    |---|---|---|
    | X (crown) | **0.22** | 0.80 |
    | Y (12 o'clock) | **0.26** | 0.77 |
    | Z (screen) | **0.33** | 0.77 |

  The crown's bearing across the ten squats is +4, −1, −26, −56, −73, +17, +84,
  +150, −166, −178 — the whole circle. WITHIN a set it holds to 9–13 degrees, so
  the posture is stable and the owner's description of it is right; it is
  BETWEEN sets that the bearing moves. A hand resting on a bar behind the neck
  does that; a hand gripping a straight bar does not, which is why bench sits at
  0.80.

  **FIVE explanations are ELIMINATED. Do not re-open them.** The crown
  convention (tried, 6 of 10, rejected); camera side (owner-confirmed 2026-08-25
  — every squat from the right except `squat_145x4_2_20260817`); a mirrored clip
  (owner: clips are never flipped); synchronisation (the half-rep lag that lifts
  the horizontal to +0.61…+0.84 takes the VERTICAL from 2–4 cm to 51–86 cm, so
  τ=0 is right); and a stale tracker cache (all thirteen tracked on one commit).

  **What is left.** A capture-time sign calibration — a deliberate known-direction
  move during the opening hold — is the only route that recovers the direction
  without the video. The walkout will NOT serve: pre-rep integration drift is
  9.5–22 m over 25–32 s, burying a ~1 m signal. The SSB squats are the natural
  experiment for whether GRIP is the variable, and they are recoverable once the
  tracker handles 720p.

- **Should `deadlift_160x6_1_20260818` be excluded from scoring IN CODE?**- **Should `deadlift_160x6_1_20260818` be excluded from scoring IN CODE?** It is
  the only strapped capture in the corpus, the watch moved, and it should
  referee nothing. Excluding it changes what every corpus-wide median means, so
  it is a decision and not a tidy-up. Until it is taken, exclude it by hand and
  say so. See H20 and the *Reading a number* section of `CLAUDE.md`.
- **Wire `capture.fore_aft_flags` in, or delete it?** See above.
- **`metrics.vs_truth` still chooses the axis sign by correlating with the
  video**, so no score it reports can penalise a mirrored set — which is half of
  why H44's defect survived so long, the other half being that a near-
  perpendicular axis FLATTENS the curve and rms rewards that. The owner has asked
  for "report both": keep the fitted flip so every existing number stays
  comparable, and report the shipped-sign error and the video in anatomical
  coordinates alongside it. **Not yet built** — `metrics.py` is a `main` module
  and was out of scope for H44's branch. Until it is, the gallery is showing a
  BETTER sign than the pipeline ships, because it draws `curve_pipeline` after
  the flip, and every camera-left capture (all ten deadlifts, plus
  `squat_145x4_2`) is drawn mirrored against every camera-right one.

## Measurement debt

- **Nothing has been re-measured on 36 captures.** Every corpus-wide median in
  these docs — H17's scorecard included — is the 29-capture figure from
  2026-08-17. Five captures arrived on 2026-08-20 and all five track at 100%
  coverage; two are among the best-conditioned in the project.
- **C28b and C29 have never been re-run with step 6 applied.** Every number in
  P6 was measured with `d` off, and `d` is the term that recovers most of the
  deadlift horizontal *acceleration* channel. Do the two compose, or correct the
  same thing twice? This was `analysis/C31b_STATE.md` item B until that file was
  deleted on 2026-08-25; its substance is the two sentences above, and
  `git show c29ec71:analysis/C31b_STATE.md` has the rest.
- **`bench_spoto_95x5_2` is the capture to explain, and this entry named the
  WRONG ONE until 2026-08-26.** Measured through the shipped pipeline, `_1`
  beats the flat-line null at 1.25 and `_2` is the only capture in the corpus
  that does not, at 0.75 on 5.11 cm. H40's quadratic takes `_2` to 1.81 on 2.12
  cm, so it no longer loses — and that is not an explanation: it is still the
  worst bench in the corpus by 40%. The referee half of the old note stands and
  is not reassigned here, because the capture it was written about may be a v1
  name and v1 cannot be re-run: one of the pair reproduced the old referee to
  0.01 when its session-mate crossed, so half of P2's referee-versus-pause
  tension was a referee artefact and half is real. Which capture that was needs
  re-deriving before it is quoted again.
- **The suite's standing baseline is 33 failures, and nothing in these docs said
  so.** Measured 2026-08-26 on `df5607f`: 33 failed, 667 passed, 32 skipped, 1
  xfailed. Several commit messages through H40 report "20 failures, unchanged
  from main", which is stale — quote 33 and re-measure before quoting it again,
  because an unrecorded baseline is how a new failure hides in an old number.
  Nobody has triaged the 33.
- **`README.md`'s layout table has two stale lines**, both older than H43 and
  neither caught by `tests/test_docs.py`. It lists `src/truth.py` as a live
  module — it was deleted at H21 and the gate deliberately exempts the name, so
  a live pointer in a layout table slips through — and it calls step 8 the "PCA
  display axis", which H9 replaced with the attitude-derived axis. Recorded, not
  fixed: neither is what H43 changed.
- **`deadlift_190x3_20260818` improves under every arm of H27's correction**,
  reaching `beats_null` 1.69, the highest any deadlift has scored here. It is
  also the capture H20 left open as elevated. n = 1, on the one capture that was
  already anomalous. The thing to ask is whether its error really is closer to
  uniform, which would make it a different failure rather than the same one
  inverted.

## The binding constraint

**The horizontal spec needs the attitude 2.7x tighter than Core Motion gives.**
Established 2026-08-26 (H42) and it reframes what is left to do. The mid-rep
bump implies a tilt of 0.13 deg median; P5 measured attitude error at a still
hold at 0.05-0.14 deg; 1 cm of bump at a 3.1 s rep needs 0.049 deg. Those are
the same quantity, measured three ways, and the reconstruction is already close
to what the attitude permits.

So the remaining horizontal error is **not a modelling problem**, and no step
downstream of the attitude can remove it. What is still worth doing:

- estimate the per-rep bump where an anchor exists and subtract it. **Done for
  bench and LANDED** (H40/H43, `correct.QUAD_LIFTS`): 1.81 -> 1.30 cm and 7 of 7
  beating the null. Squat is a wash and deadlift is refused, so this route is
  spent unless a better anchor appears;
- anything that improves the ATTITUDE itself, which needs information the watch
  does not have during motion — P4/P5 close the obvious routes;
- and accept that squat and deadlift are anchor-limited, not model-limited.

## Open problems

Stated in full, with their evidence, in `FINDINGS.md`. What is *open* about each:

- **B3 — CLOSED BY MEASUREMENT, 2026-08-23, and not in the direction expected.**
  The premise is confirmed and stronger than recorded: over 111 refereed reps
  the bar misses closing horizontally by a median of **1.61 cm**, only 33% of
  reps close inside the 1 cm spec, and forcing them shut injects ~0.9 cm rms.
  But an **oracle given the true non-closure gains nothing** — +0.15 cm bench,
  +0.33 deadlift, −0.61 squat, −0.18 corpus-wide, better on 50% of reps. There
  is no estimator worth building behind a ceiling of zero. See `FINDINGS.md`
  and `analysis/83`. **What replaced it is sharper (2026-08-23):** the error is
  a BULGE peaking at phase 0.56, the endpoint carries 45% of it, and an oracle
  over polynomial order says a per-rep QUADRATIC would reach 0.71 cm — inside
  spec. On deadlift that bulge scales as a·T²/8 with the implied `a` inside the
  range P6 measured, so the live question is an estimator for a per-set constant
  acceleration offset. H27 built one from the pull anchors and it was too large
  on 9 of 9 by a median 4.6×; the mechanism was right and the estimator was not.
  See `FINDINGS.md` P3 and `analysis/84`.
- **The lockout-anchor bump correction on bench is BUILT and LANDED**, and this
  entry is kept only because the numbers it used to carry are quoted elsewhere.
  It shipped as step 7's quadratic term restricted to bench's fore-aft axis
  (`correct.QUAD_LIFTS`), reaching **1.81 -> 1.30 cm** and taking bench from six
  of seven captures beating the flat-line null to seven of seven. The 2.09 ->
  0.98 cm this entry once promised was measured through a harness with an
  intercept and is withdrawn. Squat is a wash and deadlift is refused, so the
  route is spent unless a better anchor turns up. See `analysis/90`.

- **The rest-ZUPT bump correction, ready to build and not built.** H36/H37: the
  rest-to-rest velocity change predicts the mid-rep bump at Pearson +0.59, and
  applied with its calibrated gain of 0.173 takes deadlift 3.10 -> 2.66 cm under
  leave-one-capture-out, against an oracle ceiling of 1.88. The gain is
  understood — it is the least-squares attenuation `r*sd_o/sd_e`, verified as an
  identity — and stable at 0.157-0.218 across held-out captures. **What is not
  settled is whether it should ship**, because it improves the median while
  helping only 48% of reps, and because it introduces a calibrated constant into
  `correct.py`. That is a decision, not a measurement. **And it is near its
  ceiling**: the parabola is only 44% of deadlift's post-closure error, so
  r = 0.594 is close to what the model allows and better estimation will not
  pay. See `FINDINGS.md` and `analysis/86`, `87`, `88`.

- **B6 / P3 / P6 — a deadlift correction that meets all three requirements at
  once.** **Now sized (2026-08-24):** the term B6 is chasing is 56% of
  deadlift's post-closure error energy, concentrated in the k = 3 mode of
  `sin(kπs)` — the signature of something localised, i.e. the landing. Bench
  carries 6% and squat 17% in the same modes, which is why B6 has always been a
  deadlift problem. Local in time (B7, B6, C19 and C28b each failed this); boundaries not
  on the impacts, or step 7 annihilates it (C29); and it must cover every rep
  (the owner's ruling, H23). H24's final cut is the first frame to meet all
  three — and it still reaches only `beats_null` 0.77, worse than drawing no
  fore-aft motion at all, while H24b found it damages the vertical past spec.
  **Nothing is proposed for the pipeline.** Requirement 2 is about where the
  detrend's *boundaries* sit and requirement 3 is about which samples are
  *covered*; nothing says one implies the other, and nobody has tried a frame
  that separates them.
- **D — replace the remaining synthetic tests.** Gates 5 and 6 are deleted; keep
  the algebraic-identity tests and replace the rest with real-data gates.
  Largely done incidentally — worth a pass to confirm nothing behavioural
  survives.

---

## Capture protocol

Not code, and the highest value per effort available. *Completed items and the
reasoning behind them are in `FINDINGS.md`.*

- **MARK AN UNUSUAL CAMERA SIDE IN THE FILENAME. Owner's convention,
  2026-08-25.** Normal is bench and squat from the lifter's RIGHT and deadlift
  from their LEFT. When a clip is filmed from the other side, put a bare `l` or
  `r` token in the stem — `squat_140x4_1_l_20260901.mov`. `tracked.camera_side`
  reads it LITERALLY and it outranks `CAMERA_SIDE_EXCEPTIONS`, so a redundant
  marker is harmless and can never invert anything; a MISSING one on an unusual
  clip scores it mirrored with nothing to say so, which is why this is a capture
  rule and not a code rule. Before this the side lived in a hardcoded dict that
  only the repo knew about.

- **NO LIFTING STRAPS. Owner's decision, 2026-08-19, and it is the only rule
  here that has already cost a capture.** Straps put
  the watch further up the forearm and let it move: `deadlift_160x6_1_20260818`
  invents 19.9–27.9 cm of per-rep fore-aft where its own unstrapped twin invents
  5.4–7.7 and the bar really moved 4.4–6.0, reconstructing at 14.91 cm against
  the twin's 1.97. This supersedes H20's own recommendation, which was to
  *record* straps per capture — omitting them is better, because the effect is
  large, invisible in both the IMU log and the video, and a recorded-but-present
  confound still has to be excluded from every corpus median by hand.

- **Two deadlift sets, one each, each testing something no capture in this
  corpus can** (H10/B4). Same session, same grip, same everything else — the
  point is to vary ONE thing.

  1. **A deadlift filmed from the lifter's RIGHT.** Every deadlift here is
     filmed from the LEFT, so `tracked.CAMERA_SIDE` is perfectly confounded with
     the lift. **Prediction, written down before the capture: every sign in
     `project.FORE_AFT_SENSE` should invert while `sign_agrees_with_geometry`
     stays TRUE.** *(The equivalent experiment on a SQUAT has since run and the
     prediction FAILED — H15 — so this is now a re-test on the lift the
     derivation was built for, not a first look.)*
  2. **A DOUBLE-OVERHAND deadlift.** The owner grips mixed with the left hand
     supinated and the watch is on the left wrist, so `FORE_AFT_SENSE["deadlift"]`
     is −1. **Prediction: the screen normal flips to point ANTERIOR and that
     entry becomes +1.** If it does not, the sign is not coming from the grip.
     Lighter is fine — this is a geometry capture, not a strength one.

  *Both are worth more than another set at the same angle: what limits the
  deadlift horizontal now is not the pipeline, it is that every corrected number
  sits inside the referee's own 3.0 cm of fore-aft wander at lockout, and that
  the two constants carrying the result — `BAR_ANGLE_DEG` and `FORE_AFT_SENSE` —
  are fitted or derived on a corpus that varies neither camera side nor grip.*

- **Nothing is wanted here for the quadratic detrend.** A set paused partway
  through a rep was proposed on 2026-08-23 and **withdrawn the next day on the
  owner's rule: the capture must never affect the set.** Pausing before and
  after is fine and the protocol already does it. The rule is right on its own
  terms and the proposal was also unnecessary — the deadlift already carries the
  missing constraint, because the bar rests on the floor between reps. See
  `FINDINGS.md` and `analysis/86`.

- **A deadlift DOUBLE.** A deadlift set has no gap between reps, so no
  truncation of a longer set can imitate one; deadlift doubles remain the one
  short-set case unvalidated end to end. Carried from G3.

- **A set whose reps genuinely DIFFER in shape.** `correct.fit_drift_tilt`
  assumes a set's reps should agree and pulls them together when they do not,
  and nothing in this corpus can tell that premise from a correct one. A set
  with a deliberately changing bar path — first reps clean, last reps drifting
  forward — is the only named way to catch step 5b removing real signal.

- **Three still holds at different wrist postures, not two.** Five seconds of
  capture and no code. C28 proved two holds can *never* separate the attitude
  tilt leak from the accelerometer bias: `R_open − R_close = R_open(I − Δ)`, and
  a relative rotation fixes its own axis, so the difference of two rotation
  matrices is rank ≤ 2 exactly. A third posture breaks the degeneracy.

- **A capture with the session running and 30+ s of wrist-down.** C16 put the
  `HKWorkoutSession` back after C7 removed it and lost; what is wanted now is
  the same test *with* the session. If the rate still drops, the session is not
  what keeps Core Motion alive. Check gaps in `dt`, never the sample counter,
  which rises either way. **Every capture taken between C7 and C16 is suspect**
  and any showing wrist-down truncation should be re-taken.

- **Film a bench single, with the watch on.** One was filmed on 2026-08-01 and
  that session produced no IMU log, so it still cannot answer the question.
  C5's singleton rule ranks by concentric displacement and `bench_92.5x2`'s
  unrack moves the bar *further* than its reps, so a bench single is predicted
  to segment onto the unrack. The video says the prediction is plausible — the
  unrack excursion reaches 14 cm fore-aft against a press of a few.

- **Film a plumb line once**, to put a number on lens distortion.

- **Tape the lockout height.** Deadlift bar centre at lockout, once. It would
  turn `VERTICAL_ROM_M`'s deadlift ceiling from a bound into a measurement and
  let the video be calibrated against it rather than flagged by it.

- **Step the camera back**, still worth it for bench: its plate sits against
  clutter and the seed is hand-placed, carrying ~4% on every bench distance that
  nothing checks. *(The deadlift and squat halves of this item were answered by
  stickers rather than by moving the camera — the camera never moved.)*
