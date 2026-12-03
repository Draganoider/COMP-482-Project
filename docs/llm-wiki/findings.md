# Findings

Measurements from running **this repository's code**, newest first. Every entry needs its
conditions (see [README.md](README.md)). File an **Experiment result** issue if that's easier, then
copy the result here. The report's results section is written from this page only.

**AI assistants:** never add a number you didn't get from a run, and never fill a table with
expected values (AGENTS.md hard rule 1).

---

## Hypotheses to test

What the analysis predicts and the experiments must confirm or refute. Filled in from the proposal's
evaluation plan. Whoever answers one moves it into a dated entry under Results.

| # | Hypothesis (from the analysis) | Experiment | Status |
|---|---|---|---|
| H1 | Edmonds-Karp's augmenting-path count stays within its O(VE) bound and its time within O(VE²); Ford-Fulkerson's depends on the flow value, so it can win when flows are small | E1 | Partly supported |
| H2 | Closing a road on a minimum cut always lowers the max flow. Roads on no minimum cut can lower it too (closing one can create a new, smaller cut), so the cut alone can't rank closures and E2 re-solves for every road | E2 | Partly supported |
| H3 | Widening a min-cut road is not always the best single road to widen: with several minimum cuts it may change nothing, which brute force will show | E3 | Supported |
| H4 | With no fire, the cars out within *T* never exceed layer 1's rate × *T* or the number of households that can reach a shelter at all, and approach the smaller of the two as *T* grows (Ford and Fulkerson's temporally repeated flows give the exact form, with the routes' travel times). Road closures and a later evacuation order push it lower | E4 | Partly supported (2026-12-02): the bound holds and closures only lower the count; with unlimited cars per home the count approaches rate × *T*, but with 10 per home it reaches only 51% of the households bound by 24 minutes |
| H5 | The max-flow plan never gets fewer cars out than everyone taking their shortest route, and the gap is largest when one shelter is nearest to most households | E5 | Open |

---

## Entry format

```markdown
### <short title> (YYYY-MM-DD)

**Hypothesis:** H<n>, or what you set out to learn.
**Command:** the exact command from the README, with its arguments.
**Commit:** short hash. **Machine:** CPU, RAM, OS, language version. Plugged in, nothing else running?
**Inputs:** generator or dataset, sizes, seed(s), repetitions per size.
**Result:**

| n | Algorithm A (median ms) | Algorithm B (median ms) | Ops A | Ops B |
|---|---|---|---|---|

**Plot:** `results/<file>.png`
**What it shows:** one or two sentences. Does it confirm the hypothesis? Where does it not?
**Caveats:** anything that limits it (small sizes, noisy machine, one seed).
```

---
## Results

### The map's schedules drive loops instead of waiting; drawn as waits, and checked smooth (2026-12-02)

**Hypothesis:** none; what the time view (issue #49) should draw. Watching #47's view, Edmonds-Karp's
cars seemed to shuttle back and forth near the exits instead of queueing.

**Command:** `python experiments/export_app_timeline.py` (each max flow 4.5 to 10.0 s in one run;
two full runs wrote byte-identical files). Route loops counted from the export's routes and from
`decompose_flow` on the solvers' own flows.

**Commit:** branch `claude/animation-rework-5caeb2` off `19ad201`, with this pull request's
`export_app_timeline.py`. **Machine:** AMD64 Family 26 Model 36 (AuthenticAMD), Windows 11
(10.0.26300), Python 3.14.3.

**Inputs:** the six scenarios of the 2026-12-02 entry below (E4's model, 45 s steps, 24 minutes,
10 cars per home).

**Result:** a loop is a stretch of a route that leaves an intersection and comes back to it.
Replaced by waiting at that intersection (`wait_instead_of_loops`, plan D19), the schedules hold
more cars, and more of them where the road ahead is full:

| Scenario | Solver | Routes with a loop (of all) | Loops | Most cars held in one step, raw → loops as waits | Of which blocked, raw → as waits | Car-steps held (blocked), as waits | Biggest jam (cars waiting for one road) |
|---|---|---|---|---|---|---|---|
| No fire | Ford-Fulkerson | 320 of 400 | 746 | 1,440 → 1,450 | 310 → 320 | 30,050 (6,570) | 90 |
| No fire | Edmonds-Karp | 165 of 400 | 205 | 90 → 660 | 80 → 250 | 7,750 (2,850) | 40 |
| East, calm | Ford-Fulkerson | 311 of 397 | 724 | 1,370 → 1,470 | 390 → 370 | 26,800 (6,760) | 70 |
| East, calm | Edmonds-Karp | 165 of 397 | 205 | 90 → 660 | 80 → 250 | 7,750 (2,850) | 40 |
| West, Santa Ana | Ford-Fulkerson | 266 of 340 | 615 | 1,210 → 1,230 | 270 → 280 | 27,080 (4,840) | 100 |
| West, Santa Ana | Edmonds-Karp | 120 of 340 | 148 | 70 → 470 | 70 → 180 | 5,230 (1,730) | 30 |

In the raw flows, 116 of Edmonds-Karp's 400 no-fire routes drive the same road more than once;
none does after the change, and no route comes back to an intersection (the tests check it). The
cars out at every step and the minimum cut are unchanged. Edmonds-Karp's raw schedule sends every
car that gets out from home at step 0 (400 of 400 routes); as waits, 325 leave at step 0 and the
rest later. The files are 227 to 335 KB.

On the page, stepping the clock one model second at a time through each scenario, a car moved at
most 14 m, a jam changed by at most 0.67 cars, an exit circle by 0.22 px and the cars-out count
by 8: nothing snaps between steps (checked in the browser on the page's own layers, Edmonds-Karp
schedules).

**What it shows:** the "Edmonds-Karp holds at most 90 cars" result of the entry below was partly
an artefact: its shortest augmenting paths reach the exits' later time copies by driving round
blocks, which costs no more than waiting. Both solvers' flows are full of such loops, and the
max-flow value can't tell a loop from a wait. Drawn as waits, cars queue where they wait for a
full road; the biggest jams the export names with no fire are on Marquez Avenue, Pacific Coast
Highway and Ocean Avenue.
Edmonds-Karp still holds about a quarter of Ford-Fulkerson's car-steps, so it stays the default.

**Caveats:** a loop is replaced only where every holdover edge it needs exists (the intersection
is open throughout); none was kept in these six files. Which loops a flow has depends on the
solver's path order, so these counts describe these two flows, not the problem.

### The evacuation over time on the map: schedules, queues and the time-expanded cut (2026-12-02)

**Hypothesis:** none; what layer 2's time-expanded max flow looks like step by step, for the map
app's time view (issue #47).

**Command:** `python experiments/export_app_timeline.py` (57 s wall time in one full run; each
max flow took 4.1 to 10.0 s over three runs).

**Commit:** branch `claude/map-animation-05c3b3` off `17269f1`, with this pull request's
`export_app_timeline.py` and `TimeExpanded.road_copy_of`. **Machine:** AMD64 Family 26 Model 36
(AuthenticAMD), Windows 11 (10.0.26300), Python 3.14.3; other programs running. Times are single
runs, for orientation only.

**Inputs:** E4's model exactly (the script imports E4's functions): the committed snapshot, 785
homes, 33 shelters, 45 s steps, a 24-minute horizon (32 steps, D16), 10 cars per home (D17),
E4's fires `east` in calm air and `west` under the Santa Ana wind. Each scenario solved with our
Ford-Fulkerson and our Edmonds-Karp, decomposed by `decompose_flow`, cut by `min_cut`.
Deterministic: two full reruns wrote byte-identical files.

**Result:**

| Scenario | Solver | Cars out by 24 min | Out by 6 / 12 / 18 min in this schedule | Most cars held at intersections in one step (of which blocked) | Car-steps held (blocked) |
|---|---|---|---|---|---|
| No fire | Ford-Fulkerson | 4,000 | 660 / 1,090 / 1,760 | 1,440 (310 at most) | 28,560 (6,370) |
| No fire | Edmonds-Karp | 4,000 | 1,840 / 2,660 / 3,370 | 90 (80) | 340 (300) |
| East, calm | Ford-Fulkerson | 3,970 | 630 / 1,160 / 2,030 | 1,370 (390 at most) | 24,860 (6,530) |
| East, calm | Edmonds-Karp | 3,970 | 1,810 / 2,630 / 3,340 | 90 (80) | 340 (300) |
| West, Santa Ana | Ford-Fulkerson | 3,400 | 630 / 1,000 / 1,460 | 1,210 (270 at most) | 25,940 (4,710) |
| West, Santa Ana | Edmonds-Karp | 3,400 | 1,840 / 2,530 / 3,000 | 70 (70) | 290 (270) |

"Blocked" means the car's next road could take no more cars at that step (its road copy was full,
or the fire had closed it). For comparison, E4's own max flows at those shorter horizons
(`results/e4/e4_fire_cost.csv`, 10 per home) are 1,860 / 2,670 / 3,370 with no fire, 1,830 /
2,640 / 3,340 for east calm and 1,860 / 2,540 / 3,000 for west Santa Ana.

| Scenario | Time-expanded minimum cut | Road copies on it | Roads they belong to | Homes whose supply edge is on it |
|---|---|---|---|---|
| No fire | 4,000 | 181 | 10 | 219 |
| East, calm | 3,970 | 181 | 10 | 216 |
| West, Santa Ana | 3,400 | 142 | 11 | 198 |

Both solvers give the same cut in every scenario (the tests check it). Every scenario's flow
decomposes into 10-car routes, one per home that sends cars (400, 397 and 340 homes), with no
cycles. The six files are 221 to 324 KB.

**What it shows:** a max flow on the time-expanded network fixes how many cars get out by the
horizon, not when: the two solvers reach the same count with very different schedules.
Ford-Fulkerson's depth-first paths hold cars at intersections for many steps although the road
ahead has room (three-quarters or more of its held car-steps), so its holdover flow is mostly slack, not
queueing. Edmonds-Karp's shortest augmenting paths use few holdover edges, so its cars leave and
drive at once, and its 24-minute schedule comes within 20 cars of E4's separately solved maximum
at 6, 12 and 18 minutes (equal at 18 minutes in all three scenarios). The minimum cut, which is
the same for every max flow, is the robust bottleneck: 10 roads (11 with the western fire)
carry every road copy on it, and the rest of the cut is homes that get all their cars out.

**Caveats:** one machine; each solve timed once per run. The schedules are two particular max
flows; an earliest-arrival flow (one that maximises the cars out at every step at once) is not
computed, so "within 20 cars" is an observation about these inputs, not a property of
Edmonds-Karp. Queues depend on D16's rounding of travel times up to whole steps and on D17's
assumed 10 cars per home.

### E4: How much the fire costs, against layer 1's rate × time (2026-12-02)

**Hypothesis:** H4. With no fire, the cars out within *T* never exceed layer 1's rate × *T* or the
cars at homes that can reach a shelter at all, and approach the smaller of the two as *T* grows;
road closures push the count lower.

**Command:** `python experiments/e4_fire_cost.py` (about 14 minutes on the machine below).

**Commit:** `81562cb` (the code that ran; the map plot was redrawn afterwards with only its titles
changed). **Machine:** AMD Ryzen AI 9 HX 370, 31 GB RAM, Windows 11, Python 3.14.3, on mains
power. Other programs (other development sessions) were running, so the times below are rough.

**Inputs:**

- The committed snapshot `data/palisades_roads_snapshot.graphml` with the baseline capacities,
  and the 785 homes and 33 shelters of `experiments/evacuation_network.py` (D14). Layer 1's rate,
  recomputed by the script: **45,600 cars/hour**.
- **Time step 45 s** (plan D16): every capacity becomes a whole number of cars per step (10, 20,
  30 or 40), with nothing lost to rounding. **Horizons** *T* = 3, 6, 12, 18 and 24 minutes (4 to
  32 steps).
- **Travel times:** length over speed, rounded up to whole steps. The speed is OSM's `maxspeed`
  where the road has one (852 of 2,303 roads), otherwise an assumed limit by road type: 25 mph
  residential and unclassified, 30 tertiary, 35 secondary, 40 primary, 45 trunk.
- **Fire:** a 67 × 70 grid of 100 m cells (4,690 cells) over the roads plus a 500 m margin;
  still-air spread rate 40 m/min; winds **calm** (strength 0) and **Santa Ana** (strength 0.8,
  blowing towards the south-west, bearing 225°: 72 m/min downwind, 8 m/min upwind). Ignition
  points (latitude, longitude): **north** (34.060, −118.530), in the hills just north of the
  homes; **east** (34.042, −118.500), about 500 m west of the eastern exits; **west** (34.045,
  −118.550), about 600 m east of the western exits. These are illustrative choices, not
  calibrated values.
- **Supply:** unlimited cars at every home, and an assumed 10 cars at each of the 785 homes
  (7,850 cars; households aren't modelled, plan Q10; the assumption and why 10 are plan D17).
- Nothing is random, so there are no seeds; a rerun gives the same inputs and the same counts.
  Each max flow was solved once (Ford-Fulkerson; Edmonds-Karp too on the no-fire networks).

**Result, no fire.** Cars out by *T* (Ford-Fulkerson; Edmonds-Karp gave the same value in all 10
no-fire runs):

| *T* (min) | Rate × *T* | Cars out, unlimited supply | Ratio | Homes that can reach a shelter by *T* | Their cars (10 each) | Cars out, 10 per home |
|---|---|---|---|---|---|---|
| 3 | 2,280 | 2,160 | 0.947 | 126 | 1,260 | 1,120 |
| 6 | 4,560 | 4,440 | 0.974 | 255 | 2,550 | 1,860 |
| 12 | 9,120 | 9,000 | 0.987 | 642 | 6,420 | 2,670 |
| 18 | 13,680 | 13,560 | 0.991 | 780 | 7,800 | 3,370 |
| 24 | 18,240 | 18,120 | 0.993 | 785 | 7,850 | 4,000 |

**Result, the fire's cost:** cars out with no fire minus cars out with the fire, with unlimited
supply (in brackets, with 10 cars per home). Roads closed count each direction separately.

| Fire | *T* = 6 | *T* = 12 | *T* = 18 | *T* = 24 | Roads closed by 24 min |
|---|---|---|---|---|---|
| north, calm | 0 (0) | 0 (0) | 0 (0) | 0 (0) | 51 |
| north, Santa Ana | 0 (0) | 0 (0) | 0 (0) | 0 (0) | 198 |
| east, calm | 0 (30) | 310 (30) | 1,280 (30) | **2,640, 14.6%** (30) | 234 |
| east, Santa Ana | 0 (50) | 80 (30) | 500 (30) | 1,360 (30) | 420 |
| west, calm | 0 (0) | 0 (40) | 110 (200) | 470 (430) | 291 |
| west, Santa Ana | 0 (0) | 110 (130) | 480 (370) | 880 (**600, 15.0%**) | 178 |

At *T* = 3 the only cost was 10 cars, from the eastern fires with 10 cars per home.

**Size and work.** At *T* = 24 min (32 steps) with no fire, the pruned expanded network had 19,505
nodes and 70,280 edges (without pruning it could have up to 33 × 874 + 2 = 28,844 nodes).
Ford-Fulkerson found 1,787 augmenting paths in 72.7 s; Edmonds-Karp found 1,808 in 89.5 s.
Ford-Fulkerson was faster at every horizon, as E1 found on the Palisades network itself. Each
fire's Dijkstra ran on all 4,690 cells in 21–47 ms, with 4,690 inserts and 4,690 extract-mins,
and 0 (calm) to 3,834 (west, Santa Ana) decrease-keys: at most 13,214 heap operations, within
the 10*N* = 46,900 bound of `analysis/fire-spread.md`.

**Travel-time rounding.** Rounding each road up to whole 45 s steps makes each home's shortest
route to a shelter take a median 3.5 times as long as at the speed limit (90th percentile 5.0
times): a median of 9.0 minutes in the model against 2.3 minutes, and at most 19.5 against 5.8
(`results/e4/e4_travel_times.csv`).

**Plots:** `results/e4/e4_cars_out.png` (cars out against *T*, with and without the fire, with
rate × *T* as a line); `results/e4/e4_fire_maps.png` (each fire's arrival times and the roads it
closes by 24 minutes). Tables: `results/e4/e4_fire_cost.csv`, `results/e4/e4_fire.csv`,
`results/e4/e4_road_closing.csv`.

**What it shows: H4 is partly supported.**

- **The bound holds.** In all 80 runs the cars out never exceeded rate × *T* nor, with a supply,
  the cars at homes that can reach a shelter by *T*. The fire never raised the count.
- **With unlimited cars per home, the count approaches rate × *T*.** It falls short by exactly
  120 cars at every horizon, so the ratio rises from 0.947 at 3 minutes to 0.993 at 24. A
  constant gap is what Ford and Fulkerson's temporally repeated flows predict
  (`analysis/time-expanded.md` section 4): the cars still on the road at *T*.
- **With 10 cars per home, it does not approach the smaller bound within 24 minutes.** From 18
  minutes on, the smaller bound is the 7,800–7,850 cars at homes that can get out, but only
  4,000 are out by 24 minutes (51%), gaining about 105 cars a minute at the end. Layer 1's rate is
  carried almost entirely by homes next to the exits (*Flow decomposition of the baseline max
  flow* below: 40 of 785 homes send flow), so once their cars are out, the rest leave through the
  interior roads far more slowly than 45,600 an hour. Rate × *T* is a poor guide here, and the
  households bound isn't reached within the horizons we could solve. Whether it is reached later
  was not measured.
- **Which fires close roads in time.** All six fires close roads within the horizons: by 24 minutes, 51 (north,
  calm) to 420 (east, Santa Ana) road directions. Closing roads costs cars only when the closed roads
  are ones the flow needs before *T*. The north fires close only roads into the hills and cost
  nothing. The east fires cost from 12 minutes on and the west fires from 12 or 18 minutes (table
  above); the clearest case is the calm east fire, 2,640 cars by 24 minutes. The ignition points
  were changed once, before this run: a 6-minute smoke test with a first set (north at 34.066,
  −118.530, in hills with no roads, a centre point, and east at 34.040, −118.502) showed the
  north fire reaching no road. So north was moved to the edge of the homes, the centre point was
  replaced by one near the western exits, and east moved about 300 m. After the full run, no input was
  changed.
- **The fire costs most when it reaches the exits' side of the area.** A calm fire 500 m from the
  eastern exits cost 2,640 cars by 24 minutes (14.6%) with unlimited supply. The same fire under
  a Santa Ana wind cost about half as much (1,360), because the wind drives it south-west, away
  from those exits, even though it closed more roads (420 against 234). The northern fire closed
  up to 198 roads and cost nothing: those roads lead into the hills, not to an exit. With 10 cars
  per home the western fires cost the most (600 cars, 15.0%, under the Santa Ana wind): they
  close the routes interior homes need rather than the exits' own capacity.

**Caveats:**

- Horizons stop at 24 minutes. The max flow's time grows steeply with the horizon (0.03 s at 3
  minutes, 73 s at 24), and the whole run already takes about 14 minutes.
- Travel times are 3.5 times too long at the median (see above), which delays the cars of distant
  homes. It doesn't affect the rate × *T* bound, which comes from capacities alone.
- The fire parameters, the speeds and the 10 cars per home are assumptions: the counts are model
  output, not forecasts. One run per configuration, and timings on a machine doing other work.

**December 1, 2026 reproducibility note:** The updated E1-E3
and sensitivity measurements were generated using the revised
33-exit evacuation model in the working tree based on commit
`528b8e2`. The original implementation commits listed below
are retained for historical traceability. The updated model and results are recorded in commit `cd20cd6`.

### Fresh-clone rerun of every experiment (2026-12-02)

**Hypothesis:** none; issue #29 checks that the README alone takes a newcomer from clone to the
recorded results, and that every rerun reproduces them.
**Commands:** the README's *Setup*, then `pytest`, `ruff check .` and every command in its
*Running the experiments* table, each run once, one after another, from the repository root.
**Commit:** `874bf9a` (test after pull request #42) for setup, tests and the seven commands from
`fetch_roads.py` to `outbound_capacity_sensitivity.py`; then `d4ea590` (after pull request #43,
the map app) for the tests again and `export_app_data.py`.
**Machine:** AMD Ryzen AI 9 HX 370 (12 cores, 24 threads), 31 GiB RAM, Windows 11 Home
(10.0.26300), Python 3.14.3, in a new virtual environment. Plugged in when checked after the runs;
not a quiet machine (the desktop app and other applications were open). Only one operating
system was available for this check.
**Inputs:** a new `gh repo clone` into an empty folder, a new `.venv`, and
`pip install -e ".[dev]"` (OSMnx 2.2.0, NetworkX 3.7, matplotlib 3.11.2, pytest 9.2.0,
ruff 0.17.6). Committed inputs and seeds only; the live OpenStreetMap download for
`fetch_roads.py`.
**Result:** wall time with PowerShell's `Measure-Command`, and how the output compares with the
committed file, line endings ignored.

| Step | Wall time | Outcome |
|---|---:|---|
| `gh repo clone` | 2.5 s | |
| `python -m venv .venv` | 19.4 s | |
| `pip install -e ".[dev]"` | 246.5 s | Installed with no errors |
| `pytest` at `874bf9a` | 39.8 s | 280 passed (pytest reports 36.0 s) |
| `pytest` at `d4ea590` | 9.4 s | 301 passed (pytest reports 7.6 s). Why the first run was slower was not investigated |
| `ruff check .` | 0.2 s | All checks passed, at both commits |
| `e1_max_flow.py` | 252.8 s | All four CSVs match on every column except the times: the 54 configurations' max flows, the 540 runs' augmenting paths and edges scanned, and the Palisades runs (max flow 45,600; 55 augmenting paths for each algorithm; 193,480 and 330,769 edges scanned). `e1_operations.png` and `e1_augmenting_paths.png` came out byte-identical; `e1_max_flow.png` differs, as its times do |
| `e2_road_closures.py` | 230.0 s | `e2_road_closures.csv` identical (2,303 rows); plot byte-identical |
| `e3_best_road_to_widen.py` | 137.0 s | `e3_widening_gains.csv` (2,303 rows) and `e3_synthetic.csv` identical; plot byte-identical |
| `capacity_sensitivity.py` | 3.3 s | Identical: 45,600 and 50,800. The README's plain command works; the `PYTHONPATH=src:experiments` prefix in the entry below isn't needed |
| `exit_corridor_sensitivity.py` | 3.8 s | Identical: 45,200, 45,600, 46,000 and 46,400 |
| `outbound_capacity_sensitivity.py` | 3.3 s | Identical: 45,600 unrestricted, 36,800 constrained, 40,800 outbound limit |
| `fetch_roads.py` | 546.2 s | Ran; see below |
| `export_app_data.py` (at `d4ea590`) | 4.0 s | `results/app/network.json` byte-identical |

The HCM-informed snippet in the entry of that name below, run from the root of the same clone,
printed 45,600, 50,800 and 44,300 cars/hour, as recorded.

E1's times are a single run on a different machine and are not comparable with the Mac table
below; this run's median of the nine configuration medians, Ford-Fulkerson against Edmonds-Karp,
was 0.1489 against 0.2315 ms at 30 nodes, and 569.9270 against 100.4939 ms at 3,000 nodes, with
Edmonds-Karp faster in 41 of the 54 configurations (40 on the Mac). On the Palisades network the
medians were 91.3948 ms for Ford-Fulkerson and 149.6647 ms for Edmonds-Karp, so Ford-Fulkerson
was faster there, as on the Mac.

`fetch_roads.py` downloaded today's OpenStreetMap data into `data/raw/palisades_roads.graphml`.
Read with NetworkX and compared with `data/palisades_roads_snapshot.graphml`: the same 874 nodes
and 2,303 directed edges, no node attribute changed, and every edge's capacity the same. 33 edges
differ: 16 list their `lanes` values in another order and 16 their `name` values, and one
`length` differs in the last digit (below 1e-9 m). Lane lists get the default lane count whatever
their order, so no capacity changes. Its other output matches what is recorded: 1,198 edges with
lane data and 1,105 without, and the same 47 boundary crossings (inside and outside node) as
`data/palisades_exit_connections.csv`, so the same 33 exits. **OpenStreetMap has not changed
in this area since the snapshot (2026-11-21) in any way the model uses.** The script now
reports 813 residential nodes, 812 of them reaching an exit and 1 not; the 811 and 2 in the
2026-11-21 entry below came from the earlier two-exit selection. The 812 include the 27
residential nodes that are themselves exits, which the model leaves out: 812 − 27 = 785, the
model's origins.

**What it shows:** following only the README, a fresh clone installs, passes its tests and
reproduces every recorded value of E1–E3, the three sensitivity runs and the map-app export.
The README gaps found on the way (PowerShell's execution policy, running from the root, how long
each command takes, the CRLF noise in `git status` on Windows) are fixed in the pull request for
issue #29.
**Caveats:** one machine and one operating system. Each command was run once, so the times are
single measurements, not medians. The OpenStreetMap comparison holds for 2026-12-02 only.


### Flow decomposition of the baseline max flow (2026-12-02)

**Hypothesis:** none; what the max flow looks like as routes, for the map app (issue #36).
**Command:** `python experiments/export_app_data.py`
**Commit:** branch `claude/map-app-426551` off `874bf9a`, with `src/evac/decompose.py` from
this pull request. **Machine:** AMD64 Family 26 Model 36 (AuthenticAMD), Windows 11
(10.0.26300), Python 3.14.3. Not timed.
**Inputs:** the baseline evacuation network (`experiments/evacuation_network.py`, committed
snapshot, 785 homes, 33 exits); Edmonds-Karp, then `decompose_flow`. Deterministic, no seed.
**Result:**

| Quantity | Value |
|---|---|
| Max flow (cars/hour) | 45,600 |
| Minimum-cut capacity / roads | 45,600 / 55 |
| Paths in the decomposition | 55 (53 carry 800 cars/hour, 2 carry 1,600) |
| Cycles removed | 0 |
| Roads per path (home to exit) | 51 paths use 1 road, 3 use 2, 1 uses 3 |
| Roads carrying flow | 60 of 2,303 |
| Homes sending flow / exits receiving flow | 40 of 785 / 33 of 33 |

**Output:** `results/app/network.json` (700 KB).
**What it shows:** the paths sum to the max flow, as the tests require. Edmonds-Karp's max flow
uses only 40 homes, nearly all one road from an exit: every residential intersection joins *s*
with an unlimited edge, so an augmenting path can start at any home, and the breadth-first search
finds the shortest ones, which start one road from an exit. Almost every route is a single road
into an exit. So the max flow says how many cars per hour the
exits can take, not which homes they come from or how cars cross the area; the map's moving cars
show exactly that.
**Caveats:** max flows are not unique, and neither are decompositions; another max-flow algorithm
or road order can give other routes with the same value. Travel times are not modelled in layer 1,
so the map's animation speed is display-only.

### Pacific Palisades Road Network (2026-11-21)

**Hypothesis:** We wanted to see if we could download real road data from Pacific Palisades and use it for our wildfire evacuation project.

**Commands:**

```bash
python experiments/fetch_roads.py
python experiments/convert_roads.py
python experiments/create_sample.py
python -m pytest tests/test_evacuation_network.py::test_palisades_sample_matches_networkx -q
```

**Commit:** `6d1c465` (original road network and capacity validation). The reproducible road-network snapshot was added in `a143941`.

**Machine:** Mac, Python 3.11.

**Inputs:**
- Road data from OpenStreetMap using OSMnx.
- A 3 km area around Pacific Palisades.
- Estimated road capacity of 800 cars per hour for each directional lane.
- A smaller sample with 30 nodes and 55 edges for testing.

**Results:**

We downloaded the Pacific Palisades road network and found 874 nodes and 2,303 directed road edges.

Out of those edges, 1,198 had lane information and 1,105 were missing it. Because of this, we used estimated lane counts for roads that did not have that information.

We also found 813 possible starting nodes near residential roads. Out of those, 811 could reach one of our selected exits, while 2 could not.

We identified La Mesa Drive and Palisades Drive as two possible exit roads because they connect to roads outside our study area.

After assigning capacities, we converted the road network into our team's FlowNetwork format. The conversion worked, and the number of nodes and edges stayed the same.

We then created a smaller network with 30 nodes and 55 edges to test the algorithms.

For the maximum-flow test, NetworkX gave us 1,600 cars per hour. Our team's Edmonds-Karp algorithm also gave us 1,600 cars per hour. It found 1 augmenting path and scanned 117 edges.

**What it shows:** We were able to download real road data, assign capacities, and convert it into the format our project uses. We also tested our team's Edmonds-Karp algorithm and got the same answer as NetworkX for our sample.

**Caveats:** The road capacities are estimates because we do not have exact traffic information for every road. Some roads were also missing lane information. The two exit roads are only possible exits for our model, and we still need to do more testing with larger networks and different road conditions.

**Update (2026-12-01):** The original exit-selection
method described above has been superseded by an improved
boundary-crossing analysis.

The updated analysis identified 47 directed outbound
connections across 33 distinct boundary exit nodes.
La Mesa Drive was excluded because its candidate node
has no incoming directed road edges in the retained network.

The updated evacuation model connects 785 reachable
residential origins to 33 modeled boundary exits,
producing an augmented network of 876 nodes and 3,121 edges.

The original road-network snapshot remains unchanged.
The updated selection methodology and all 33 exit nodes
are documented in [experiments/README.md](../../experiments/README.md).

The original 30-node sample validation remains valid
and is separate from the updated full-network experiments.

### E1: Ford-Fulkerson vs Edmonds-Karp (Updated 2026-12-01)

**Hypothesis:** H1 predicts that Edmonds-Karp's augmenting-path count stays within O(VE), with time complexity O(VE²), while Ford-Fulkerson's work depends on the maximum-flow value and may be faster for small flows.

**Commands:**

```bash
python experiments/e1_max_flow.py
```

**Original implementation commits:** `ff9aa52` (expanded benchmark and documentation), `a7d2811` (individual measurements and updated graph).

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions during benchmarking were not recorded.

**Inputs:**
- Randomly generated directed networks with 30, 100, 300, 1,000, 2,000, and 3,000 nodes, spanning two orders of magnitude.
- Three random seeds: 42, 43, and 44.
- Maximum random edge capacities of 10, 100, and 1,000.
- An additional source-to-sink path, with each added edge assigned the selected maximum capacity.
- Five timing repetitions per network configuration, for both algorithms.
- A total of 54 synthetic network configurations and 540 algorithm executions.
- Raw augmenting-path counts, edge scans, and normalized edge scans were recorded.
- Pacific Palisades original road network: 874 nodes and 2,303 directed edges.
- Pacific Palisades augmented evacuation network: 876 nodes and 3,121 edges.
- 785 reachable residential origins connected to a super-source, with 33 boundary exit nodes connected to a super-sink.
- Estimated road capacities based on directional lane counts, using 800 cars/hour per lane.

**Results:**

We compared Ford-Fulkerson and Edmonds-Karp across 54 synthetic network configurations, using three random seeds and three capacity settings for each of six network sizes. Each algorithm was executed five times per configuration, producing 540 individual algorithm executions.

Both algorithms returned identical maximum-flow values for the paired configurations.

The table reports the median of the nine configuration-level median execution times at each network size.

| Network size | Ford-Fulkerson (ms) | Edmonds-Karp (ms) | Configurations where EK was faster |
|---|---:|---:|---:|
| 30 nodes | 0.0522 | 0.0572 | 2/9 |
| 100 nodes | 0.2290 | 0.2826 | 6/9 |
| 300 nodes | 2.5800 | 1.1940 | 8/9 |
| 1,000 nodes | 23.1382 | 4.3567 | 8/9 |
| 2,000 nodes | 48.0163 | 9.3396 | 8/9 |
| 3,000 nodes | 93.2655 | 17.4741 | 8/9 |

Edmonds-Karp was faster in 40 of the 54 configurations, while Ford-Fulkerson was faster in 14.

We also compared normalized edge scans, calculated by dividing the number of edges scanned by the total number of edges in the network. The table reports the median normalized edge-scan count at each network size.

| Network size | FF normalized scans | EK normalized scans |
|---|---:|---:|
| 30 nodes | 3.83 | 5.33 |
| 100 nodes | 6.92 | 10.10 |
| 300 nodes | 23.61 | 13.29 |
| 1,000 nodes | 69.55 | 14.30 |
| 2,000 nodes | 70.16 | 15.19 |
| 3,000 nodes | 94.44 | 19.19 |

At 3,000 nodes, Edmonds-Karp was approximately 5.34 times faster and performed approximately 4.9 times fewer normalized edge scans.

**Comparison with theoretical complexity bounds:**

We generated a second log-log graph (`results/e1/e1_operations.png`) to compare measured edge scans against theoretical upper-bound expressions.

For Ford-Fulkerson, measured edge scans were divided by `E × max_flow`, corresponding to the O(E|f*|) bound for integer capacities. For Edmonds-Karp, edge scans were divided by `V × E²`, corresponding to its O(VE²) bound.

The graph shows that Ford-Fulkerson's ratio generally increases across the tested network sizes, while Edmonds-Karp's ratio decreases. These are empirical measurements relative to asymptotic upper-bound expressions, not proofs that the algorithms achieve their worst-case bounds. The two ratios have different denominators and should not be compared directly to determine which algorithm uses fewer operations.

**Normalized augmenting-path analysis:**

We generated an additional log-log graph (`results/e1/e1_augmenting_paths.png`) using the recorded augmenting-path counts. Ford-Fulkerson's counts were divided by the maximum flow (f*), while Edmonds-Karp's counts were divided by V × E.

| Network size | FF paths / f* | EK paths / (V × E) |
|---|---:|---:|
| 30 nodes | 0.0500 | 1.8727e-3 |
| 100 nodes | 0.1000 | 1.6722e-4 |
| 300 nodes | 0.3091 | 4.0786e-5 |
| 1,000 nodes | 0.7083 | 2.6676e-6 |
| 2,000 nodes | 0.7680 | 7.5013e-7 |
| 3,000 nodes | 0.9221 | 4.4449e-7 |

Ford-Fulkerson's median normalized augmentation count approached its flow-dependent bound on larger tested networks, while Edmonds-Karp remained substantially below its O(VE) augmentation bound.

At a fixed network size of 3,000 nodes, we compared configurations with different maximum-flow values.

| Maximum flow | FF augmenting paths | EK augmenting paths |
|---:|---:|---:|
| 10 | 10 | 7 |
| 16 | 16 | 7 |
| 17 | 17 | 11 |
| 100 | 96 | 7 |
| 182 | 140 | 12 |
| 214 | 185 | 17 |
| 1,835 | 1,692 | 15 |
| 1,910 | 1,508 | 20 |
| 2,457 | 2,091 | 17 |

These measurements provide empirical evidence of Ford-Fulkerson's dependence on the maximum-flow value. Edmonds-Karp's augmentation count varied much less across the tested configurations. However, network topology, random seeds, and capacity distributions may also influence these results. The measurements are consistent with the theoretical bounds but do not prove them.

**Pacific Palisades evacuation network:**

The updated augmented evacuation network contains 876 nodes
and 3,121 edges, including 785 super-source connections and
33 super-sink connections.

Both algorithms returned a maximum flow of 45,600 cars/hour.

| Algorithm | Median execution time | Augmenting paths | Edges scanned (first run) |
|---|---:|---:|---:|
| Ford-Fulkerson | 17.5581 ms | 55 | 193,480 |
| Edmonds-Karp | 27.8347 ms | 55 | 330,769 |

Ford-Fulkerson was approximately 1.59 times faster than
Edmonds-Karp on this particular road-network benchmark.

NetworkX independently confirmed the maximum-flow result
of 45,600 cars/hour.

These results represent idealized modeled throughput from
residential origins to 33 boundary exit nodes under
unrestricted exit discharge assumptions.

**Plots:** `results/e1/e1_max_flow.png` (execution times) and `results/e1/e1_operations.png` (edge scans relative to theoretical bounds), and `results/e1/e1_augmenting_paths.png` (normalized augmenting paths).

**CSV Files:** `results/e1/e1_max_flow.csv`, `results/e1/e1_palisades.csv`, `results/e1/e1_max_flow_runs.csv`, and `results/e1/e1_palisades_runs.csv`

**What it shows:** The results provide empirical support for H1. At 3,000 nodes, Ford-Fulkerson's augmentation count generally increased with maximum flow, ranging from 10 to 2,091 augmentations, while Edmonds-Karp required only 7 to 20 augmentations. The normalized operation counts were consistent with the theoretical complexity bounds. Edmonds-Karp was faster in 40 of 54 synthetic configurations, while Ford-Fulkerson remained competitive at smaller flow values. These measurements support H1 for the tested inputs, but do not establish general asymptotic complexity bounds.

**Caveats:** The synthetic experiments used three seeds,
three maximum-capacity settings, and six network sizes,
spanning 30 to 3,000 nodes. Each generated network included
an additional source-to-sink path to guarantee connectivity,
which may influence algorithm performance. The measurements
are specific to the tested inputs and implementations and
do not prove worst-case asymptotic complexity.

Road capacities are estimates, including assumptions for
missing and ambiguous lane data. The downloaded study area
includes parts of Santa Monica. The model connects 785
reachable residential origins to 33 modeled boundary exits.

The artificial terminal connections do not account for
actual household demand, travel times, congestion, wildfire
progression, or verified evacuation safety. The baseline
also assumes unrestricted discharge at the boundary exits.

The maximum flow of 45,600 cars/hour is therefore an
idealized modeled throughput, not a validated evacuation
forecast.

### E2: Road Closure Analysis (Updated 2026-12-01)

**Hypothesis:** We wanted to find out which road closures would have the biggest effect on evacuation capacity and whether those roads were part of the minimum cut.

**Command:**

```bash
python experiments/e2_road_closures.py
```

**Original implementation commit:** `8abd041` (evacuation model, experiment code, and recorded results).

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions during benchmarking were not recorded.


**Inputs:**
- Pacific Palisades original road network: 874 nodes and 2,303 directed road edges.
- Augmented evacuation network: 876 nodes and 3,121 edges, including artificial super-source and super-sink connections.
- 785 reachable residential origins were connected to the super-source.
- 33 modeled boundary exits were connected to the super-sink.
- Source: `s` (super-source).
- Sink: `t` (super-sink).
- Estimated road capacity of 800 cars/hour per directional lane, with assumptions for missing lane information.
- All 2,303 physical directed road edges were tested individually.
- Each road closure was simulated by setting the selected edge's capacity to zero and recalculating maximum flow using Edmonds-Karp.
- Artificial super-terminal connections were excluded from the road-closure tests.


**Results:**

The baseline maximum flow was 45,600 cars/hour, matching
the minimum-cut capacity of 45,600 cars/hour. The selected
minimum cut contained 55 directed road edges.

| Measurement | Result |
|---|---:|
| Directed road closures tested | 2,303 |
| Closures reducing maximum flow | 56 |
| Closures with no capacity loss | 2,247 |
| Selected minimum-cut roads causing loss | 55 |
| Roads outside selected cut causing loss | 1 |
| Largest capacity loss (cars/hour) | 1,600 |
| Lowest remaining maximum flow | 44,000 |
| Largest percentage loss | 3.51% |

The three most damaging individual road closures were:

| Road Edge ID | Capacity Lost (cars/hour) | In Selected Minimum Cut? |
|---|---:|---|
| 3870 | 1,600 | Yes |
| 4154 | 1,600 | No |
| 4284 | 1,600 | Yes |

No individual directed-road closure reduced maximum flow
to zero.

Roads 4154 and 4284 are consecutive Palisades Drive
segments, each with a capacity of 1,600 cars/hour.

Additional NetworkX verification confirmed that both
roads belong to minimum cuts of capacity 45,600.
This establishes the existence of alternative minimum cuts.

**Plot:** `results/e2/e2_top_closures.png`

**CSV:** `results/e2/e2_road_closures.csv`

**What it shows:** H2 is partly supported. All 55 roads
in the selected minimum cut reduced maximum flow when
closed individually. Road 4154 was outside the selected
cut but belonged to an alternative minimum cut.

No damaging closure outside every minimum cut was
demonstrated. Therefore, examining only one minimum cut
is insufficient to identify every damaging road closure.

**Caveats:** Road capacities are provisional estimates.
The model connects 785 reachable residential origins to
33 modeled boundary exits and includes parts of Santa Monica.

The baseline assumes unrestricted boundary discharge.
The exits are not verified safe evacuation destinations.

Each directed road edge was closed independently.
Simultaneous closures, actual household demand, traffic
queues, travel times, and wildfire progression were not
modeled. These results describe idealized network
throughput rather than real-world evacuation outcomes.

### E3: Best Road to Widen (Updated 2026-12-01)

**Hypothesis:** We wanted to find out which road would improve evacuation capacity the most if we added one lane. We also wanted to see whether roads in the minimum cut were always the best ones to widen.

**Command:**

```bash
python experiments/e3_best_road_to_widen.py
```

**Original implementation commit:** `8abd041` (evacuation model, experiment code, and recorded results).

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions during benchmarking were not recorded.

**Inputs:**
- Pacific Palisades original road network: 874 nodes and 2,303 directed road edges.
- Augmented evacuation network: 876 nodes and 3,121 edges, including artificial super-source and super-sink connections.
- The same 785 reachable residential origins and 33 modeled boundary exits used in E1 and E2.
- Source: `s` (super-source).
- Sink: `t` (super-sink).
- Each of the 2,303 physical directed road edges was widened independently by adding 800 cars/hour of capacity, representing one hypothetical directional lane.
- Maximum flow was recalculated after each widening using Edmonds-Karp.
- Artificial super-terminal edges were excluded from widening tests.
- Synthetic networks were also tested to compare single-bottleneck and multiple-bottleneck situations.


**Results:**

The updated Pacific Palisades evacuation network had a
baseline maximum flow of 45,600 cars/hour, matching its
minimum-cut capacity. The selected minimum cut contained
55 directed road edges.

| Measurement | Result |
|---|---:|
| Directed road widenings tested | 2,303 |
| Roads with positive capacity gain | 54 |
| Roads with zero capacity gain | 2,249 |
| Largest capacity gain (cars/hour) | 800 |
| Maximum flow after best widening | 46,400 |
| Best widening candidates in selected cut | 54/54 |
| Selected minimum-cut roads with zero gain | 1 |

All 54 beneficial road widenings increased maximum flow
by 800 cars/hour and belonged to the selected minimum cut.

Road 4284 belonged to the selected minimum cut. Increasing
its capacity from 1,600 to 2,400 cars/hour produced no
improvement in maximum flow because road 4154 remained
a limiting bottleneck along the Palisades Drive corridor.

Additional NetworkX verification confirmed that roads
4154 and 4284 belong to minimum cuts of equal capacity,
establishing the existence of multiple minimum cuts.

We also tested synthetic networks to investigate how
multiple bottlenecks affect widening gains.

| Network | Original Maximum Flow (cars/hour) | Best Widening Gain (cars/hour) |
|---|---:|---:|
| Pacific Palisades evacuation network | 45,600 | 800 |
| Equal bottlenecks | 100 | 0 |
| Single bottleneck | 100 | 800 |

In the equal-bottleneck synthetic network, widening
one road did not improve maximum flow because another
bottleneck remained.

In the single-bottleneck synthetic network, widening
the limiting road increased maximum flow by 800 cars/hour.

**Plot:** `results/e3/e3_widening_comparison.png`

**CSV Files:** `results/e3/e3_widening_gains.csv` and
`results/e3/e3_synthetic.csv`

**What it shows:** H3 is supported. All 54 beneficial
widenings belonged to the selected minimum cut, but
one of its 55 roads produced no improvement.

The real-network and synthetic experiments demonstrate
that minimum-cut membership is useful for identifying
widening candidates but does not guarantee an increase
in maximum flow when alternative minimum cuts exist.

**Caveats:** Adding one directional lane is modeled
as an increase of 800 cars/hour. This is an estimated
capacity improvement, not a measured traffic rate.

Each directed road edge was widened independently.
The model connects 785 reachable residential origins
to 33 modeled boundary exits and includes parts of
Santa Monica.

The baseline assumes unrestricted boundary discharge.
Actual traffic demand, travel times, congestion,
wildfire progression, and physical road-widening
feasibility were not modeled.

These results describe hypothetical network capacity
improvements rather than verified engineering or
evacuation recommendations.

### Road-Capacity Sensitivity Analysis (Updated 2026-12-01)

**Original implementation commit:** `34faa0b`

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions were not recorded.

**Purpose:** Evaluate whether alternative road-capacity assumptions change the modeled maximum evacuation flow.

**Command:**
```bash
PYTHONPATH=src:experiments python experiments/capacity_sensitivity.py
```

**Inputs:** The committed Pacific Palisades road-network snapshot with 874 original nodes and 2,303 directed road edges. Both scenarios use the same augmented network of 876 nodes and 3,121 edges.

**Method:** The baseline retains the original estimated road capacities of 800 cars/hour per directional lane. The alternative scenario applies illustrative multipliers based on road classification: 1.00 for residential and unclassified roads, 1.25 for tertiary roads and links, 1.50 for secondary roads and links, 1.75 for primary roads, and 2.00 for trunk roads and links.

**Results:**

| Measurement | Baseline | Road-type scenario |
|---|---:|---:|
| Maximum flow (cars/hour) | 45,600 | 50,800 |
| Network nodes | 876 | 876 |
| Network edges | 3,121 | 3,121 |

The alternative scenario increased the capacities of 408 physical directed road edges, adding 190,400 cars/hour to the sum of individual road-edge capacities. Maximum flow increased by 5,200 cars/hour, or 11.40%.

**CSV File:** `results/capacity_sensitivity.csv`

**What it shows:** The modeled evacuation throughput is sensitive to the road-capacity assumptions. Increasing capacities on multiple roads does not produce an equivalent increase in overall maximum flow because network bottlenecks continue to restrict throughput.

**Caveats:** The road-type multipliers are illustrative
sensitivity assumptions, not Highway Capacity Manual-calibrated
values.

Both scenarios use 785 reachable residential origins and
33 modeled boundary exits with unrestricted discharge.
The downloaded study area includes parts of Santa Monica.

The model does not capture actual evacuation demand,
intersection delays, traffic queues, or changing wildfire
conditions. These results should not be interpreted as
validated real-world evacuation capacity.

### Exit-Corridor Capacity Sensitivity Analysis (Updated 2026-12-01)

**Original implementation commit:** `24dc5d8`

**Machine:** Apple M4 Mac, 16 GiB RAM, macOS 27.2.1 (build 26B131), Python 3.11.0. CPU load and power conditions were not recorded.

**Purpose:** Evaluate how alternative road-capacity assumptions affect the maximum evacuation flow through the selected Palisades Drive exit corridor.

**Method:** The experiment identified two consecutive directed road edges on Palisades Drive, both with a baseline modeled capacity of 1,600 vehicles/hour. Each edge was assigned an alternative capacity based on two estimated directional lanes and hypothetical per-lane capacities of 600, 800, 1,000, and 1,200 vehicles/hour. Both edges were modified together while all other road capacities remained unchanged.

**Command:**

`python experiments/exit_corridor_sensitivity.py`

**Results:**

| Assumed capacity per lane | Corridor edge capacity | Maximum flow |
|---|---:|---:|
| 600 vehicles/hour | 1,200 | 45,200 |
| 800 vehicles/hour | 1,600 | 45,600 |
| 1,000 vehicles/hour | 2,000 | 46,000 |
| 1,200 vehicles/hour | 2,400 | 46,400 |

**CSV File:** `results/exit_corridor_sensitivity.csv`

**Findings:** Unlike the previous single-exit model,
the updated evacuation network does not depend exclusively
on the Palisades Drive corridor.

Doubling the capacity of both corridor segments from
1,200 to 2,400 vehicles/hour increased overall maximum
flow from 45,200 to 46,400 vehicles/hour, an increase
of approximately 2.65%.

The results also help explain the E3 findings.
Widening either of the two consecutive corridor segments
individually produced no improvement, while increasing
both capacities together increased maximum flow.

**Limitations:** The tested capacities are hypothetical
sensitivity values, not observed traffic measurements
or Highway Capacity Manual-calibrated estimates.

The updated network uses 785 reachable residential
origins and 33 modeled boundary exits with unrestricted
boundary discharge. The study area includes parts
of Santa Monica.

Actual traffic demand, signal timing, intersection
operations, queues, travel times, and wildfire
progression are not modeled in this experiment.

The results should not be interpreted as validated
real-world evacuation capacity.

### HCM-Informed Intersection Sensitivity (2026-12-01)

**Purpose:** Evaluate how illustrative signalized intersection
capacity constraints affect modeled evacuation throughput.

**Commit:** `cd20cd6` (updated evacuation model and results).

**Machine:** Apple M4 Mac, 16 GiB RAM, Python 3.11.0.

**Reproduction command (from the repository root):**

    python - <<'PYCODE'
    from experiments.evacuation_network import build_evacuation_network
    from evac.edmonds_karp import edmonds_karp

    for scenario in ("baseline", "road_type", "hcm_informed"):
        network, source, sink = build_evacuation_network(scenario)
        result = edmonds_karp(network, source, sink)
        print(f"{scenario}: {result.value:,} cars/hour")
    PYCODE

**Expected output:**

    baseline: 45,600 cars/hour
    road_type: 50,800 cars/hour
    hcm_informed: 44,300 cars/hour

**Method:** Signalized intersections are represented by
separate entry and exit nodes connected by a capacity-limited
edge. The assumed parameters are one directional lane,
a saturation flow of 1,900 cars/hour/lane, and a green-time
ratio of 0.5, resulting in an intersection capacity of
950 cars/hour.

**Results:**

| Scenario | Maximum flow (cars/hour) |
|---|---:|
| Baseline | 45,600 |
| HCM-informed | 44,300 |
| Capacity reduction | 1,300 |
| Percentage reduction | 2.85% |

Ford-Fulkerson, Edmonds-Karp, and NetworkX agreed on
the HCM-informed maximum flow of 44,300 cars/hour.

**What it shows:** Introducing illustrative intersection
constraints reduces modeled evacuation throughput.

**Caveats:** The intersection capacities are not calibrated
against measured traffic volumes or actual signal timing.
This scenario does not represent a complete HCM analysis.

### Outbound Boundary-Capacity Sensitivity (2026-12-01)

**Purpose:** Evaluate the effect of limiting discharge
at the 33 modeled boundary exits.

**Commit:** `cd20cd6` (outbound-capacity experiment and results).

**Machine:** Apple M4 Mac, 16 GiB RAM, Python 3.11.0.

**Command:**

    python experiments/outbound_capacity_sensitivity.py

**Inputs:**

- Committed Pacific Palisades road-network snapshot.
- 785 reachable residential origins.
- 33 modeled boundary exit nodes.
- 47 directed outbound road connections preserved in
  data/palisades_exit_connections.csv.

**Method:** Estimated outbound road capacities are
aggregated at each boundary exit. Capacity-limited
connections to artificial outside nodes are added before
constructing the super-sink.

The baseline network and original road snapshot remain
unchanged.

**Results:**

| Measurement | Result |
|---|---:|
| Boundary exit nodes | 33 |
| Directed outbound connections | 47 |
| Combined estimated outbound capacity | 40,800 |
| Unrestricted baseline maximum flow | 45,600 |
| Constrained maximum flow | 36,800 |
| Capacity reduction | 8,800 |
| Percentage reduction | 19.30% |

**CSV File:** `results/outbound_capacity_sensitivity.csv`

Ford-Fulkerson, Edmonds-Karp, and NetworkX independently
returned the same constrained maximum flow of 36,800
cars/hour.

**What it shows:** Modeled evacuation throughput is
sensitive to the assumed discharge capacity at the
study-area boundary. The unrestricted baseline produces
a higher maximum flow than the constrained scenario.

**Caveats:** Outbound capacities use provisional
lane-capacity assumptions. The model does not account
for downstream congestion, actual evacuation demand,
travel times, or wildfire progression.

The downloaded study area includes parts of Santa Monica.
Boundary exits are not verified safe evacuation destinations.
This additional sensitivity experiment does not replace
the E1-E3 baseline results.

### Roadway Capacity Methodology and Data Limitations

The baseline model assumes 800 vehicles/hour per directional
lane. This is a provisional modeling assumption, not a
field-calibrated Highway Capacity Manual (HCM) estimate.

#### Missing Lane-Count Defaults

The baseline uses the same fallback lane-count rule for every
OpenStreetMap road classification, rather than assigning
different defaults by road type.

| Road type | Missing-lane default |
| --- | --- |
| Residential | 1 lane if one-way; 2 total lanes if two-way |
| Tertiary and tertiary links | Same rule |
| Secondary and secondary links | Same rule |
| Primary | Same rule |
| Trunk and trunk links | Same rule |
| Unclassified | Same rule |

For two-way roads, the model assumes an equal lane split
between directions, with at least one lane per direction.

The baseline also uses these defaults when lane information
is ambiguous or cannot be parsed.

Every estimated directional lane receives a capacity of
800 vehicles/hour, regardless of road type.

This value is an explicit simplification for the algorithms
experiments. It is not attributed to a specific HCM edition
or table. FHWA references provide engineering context,
not validation of the 800-vehicle assumption.

A lane-data audit of 2,303 directed road edges found:
- 1,124 edges with a single reported lane count
- 74 edges with multiple lane-count values
- 1,105 edges with missing lane counts

An intersection-control audit identified 27 tagged traffic-signal
nodes and 60 tagged stop-sign nodes. Traffic-control information
was unreported for 715 of the 874 network nodes.

The two limiting Palisades Drive edges have reported total lane
counts of 2 (one-way) and 4 (two-way). The model assigns two
directional lanes to each edge, assuming an even lane split
for the two-way segment. Neither edge reports speed limits,
road width, turn-lane details, or traffic-control information
at its endpoints.

FHWA's simplified capacity methodology considers facility
type, lane configuration, traffic controls, and operating
conditions. The available OpenStreetMap snapshot does not
contain sufficient information to produce a calibrated
HCM capacity estimate for the Palisades Drive bottleneck.

A separate HCM-informed scenario represents tagged traffic
signals using assumed saturation flow and effective green-time
ratios. Its intersection constraints are illustrative and do
not represent calibrated lane-group or turning-movement
capacities.

The exit-corridor experiment above evaluates sensitivity
to different hypothetical capacity assumptions. These results
are useful for comparing network behavior but should not be
interpreted as validated real-world evacuation throughput.

References:
- FHWA Simplified Highway Capacity Calculation Method:
  https://www.fhwa.dot.gov/policyinformation/pubs/pl18003/chap02.cfm
- FHWA Traffic Signal Timing Manual, Chapter 3:
  https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter3.htm
