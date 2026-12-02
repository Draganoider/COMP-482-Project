# Plan

The project's status, scope, people, decisions and open questions. What's graded is in
[assignments/project-outline.md](assignments/project-outline.md).

## Status

| Phase | Submit on Canvas | Due | Status |
|---|---|---|---|
| 1. Team formation | Team details | *TBD* | Done 2026-10-23: team of five, roles agreed, repository shared |
| 2. Proposal | 2–3 page PDF | 2026-10-31 | Done: submitted, [proposal.pdf](../report/proposal/proposal.pdf) |
| 3. Final report | 8–12 page PDF, repository link, slides (if any) | 2026-12-11 | In progress: layer 1 algorithms, Pacific Palisades road data, and experiments E1–E3 implemented and tested; report integration and review ongoing |

## Scope

**Topic 6, the Wildfire Evacuation Planner**, built in three layers. Layer 1 alone meets the
outline's bar; each later layer starts only when the one before it works and is tested.

| Layer | What | Course concepts | Status |
|---|---|---|---|
| **1. Main deliverable** | The outline's baseline and stretch goals: a Los Angeles road network (Pacific Palisades, from OpenStreetMap) with whole-number capacities in cars per hour (D10). Max flow gives the cars per hour the roads can move to **shelters** where the roads leave the area (D10); min cut finds the bottleneck roads. Then: the capacity lost when each bottleneck road closes, and the best single road to widen, against brute force | Max flow (Ford-Fulkerson, Edmonds-Karp), max-flow min-cut, brute force | In progress: algorithms, road data, E1–E3 experiments, and automated tests completed; final validation and report review ongoing |
| **2. Our extension** | A fire that closes roads as it spreads (Dijkstra over map cells, with wind). Max flow on a time-expanded network: how many cars reach a shelter before their roads close. Compared with everyone driving their shortest route to the nearest shelter (Dijkstra on the roads) | Dijkstra, max flow, graph modelling | In progress: the fire model (#31), the time-expanded network (#32) and E4 (#33) are implemented and tested, their analysis pages drafted for the Algorithms Lead; the shortest-route comparison (E5) is not started |
| **3. Presentation** | A map app: start a fire, watch every car (flow decomposition), see the bottlenecks. It only displays what the Python code computes. Built last, cut first if time runs short | Flow decomposition | Flow decomposition (#36) and the map of flows, bottlenecks and moving cars (#37, D15) built; the evacuation over time with queues, full roads and E4's fires on a time slider (#47, D18) built, and reworked to play smoothly with a clock, a cars-out bar, a chart and a "what's happening" line (#49, D19). Choosing an ignition point on the map is not |

**Current Layer 1 implementation (2026-12-01):**
E1–E3 use a shared Pacific Palisades evacuation network
with 785 reachable residential starting nodes connected
to an artificial super-source and 33 boundary exit nodes
connected to an artificial super-sink.

The boundary-crossing analysis identified 47 directed
outbound road connections across the 33 exit nodes.
The augmented network contains 876 nodes and 3,121 edges.

The baseline maximum flow is 45,600 cars/hour under
estimated road-capacity assumptions.

E2 identified 56 individual directed-road closures that
reduce maximum flow, with a largest capacity loss of
1,600 cars/hour. E3 identified 54 individual road
widenings that increase maximum flow by 800 cars/hour.

Additional sensitivity experiments evaluate alternative
capacity assumptions:

| Scenario | Maximum flow (cars/hour) |
|---|---:|
| Baseline | 45,600 |
| Road-type capacity multipliers | 50,800 |
| HCM-informed intersection constraints | 44,300 |
| Constrained outbound boundary capacities | 36,800 |

These capacity assumptions are illustrative rather than
calibrated against measured traffic conditions.

The original shelter-based objective remains part of
the project scope. The modeled boundary exits have not
been verified as safe evacuation destinations or
officially designated shelters.

The downloaded study area includes parts of Santa Monica.
Actual household demand, dynamic traffic conditions,
and downstream congestion are not explicitly modeled.

The boundary exit selection methodology is documented
in [experiments/README.md](../experiments/README.md).

The experiments that check the analysis, by layer. Their hypotheses are tracked in
[findings.md](llm-wiki/findings.md#hypotheses-to-test).

| # | Layer | Question |
|---|---|---|
| E1 | 1 | Which max-flow algorithm is faster on our inputs, and does each stay within its bound? |
| E2 | 1 | Which road closures cost the most capacity? |
| E3 | 1 | Is the min cut a good guide to which road to widen, against brute force? |
| E4 | 2 | How much does the fire cost, and how does the result relate to layer 1's rate × time? |
| E5 | 2 | How much better is the max-flow plan than everyone taking their shortest route? |

The concept page shared with the team on 2026-10-23 (link in the team's Discord) shows the three
layers and a clickable sketch on made-up data.

## Team and roles

Everyone codes and everyone writes. The roles say who coordinates what, from the outline.

| Role | Coordinates | Who |
|---|---|---|
| Project Lead | Meetings, deadlines, submitting deliverables | May Thu Soe Moe (@msoemoe18) |
| Algorithms Lead | Problem statement, pseudocode, correctness proofs, runtime analysis | Abigail Artiga @aartigapo |
| Implementation Lead | Code structure, testing, the repository README | Yevhen Mishchenko (@Draganoider) |
| Experiments Lead | Datasets, experiment scripts, result plots | Juan Razo (@JuanRazoCS1) |
| Report and Presentation Lead | Report organisation and editing, slides | Nicole Uribe (@nicolebonillaa) |

Where two roles meet, the default owner:

| Thing | Owner | Works with |
|---|---|---|
| Problem statement, pseudocode, proofs in `analysis/` | Algorithms | Implementation (does the code match?) |
| Algorithm modules in `src/` and the shared data structures | Implementation | Algorithms |
| Brute-force cross-checks and the test suite in `tests/` | Implementation | Algorithms |
| Road data and input generators in `data/`, experiment scripts in `experiments/`, plots in `results/` | Experiments | Implementation (structure, one-command rule) |
| `findings.md` entries | Whoever ran it | Experiments |
| Proposal and report in `report/` | Report and Presentation, sections assigned to everyone | Each section's author |
| Deadlines and Canvas submissions | Project | Everyone |

## Decisions

Newest first. A decision is not reopened without new evidence; add a new line that supersedes the
old one instead of editing it.

| # | Date | Decision | Why |
|---|---|---|---|
| D19 | 2026-12-02 | The map's time view (issue #49) is made for a first-time viewer: by default it shows cars, jams (cars waiting because the road ahead is full), exits and homes, with Edmonds-Karp's schedule; full roads, the per-step minimum cut, schedule slack and the schedule picker move under *More layers*. Between 45 s steps the page **interpolates** counts, sizes and colours for display, and cars drive at an even pace between the places they wait. The "what's happening now" line for each step is written by the **export**, not the page. And the export draws **every loop a route drives as waiting** where the loop starts (`wait_instead_of_loops`), when that intersection stays open | Played as #47 left it, the map snapped once per step and no one could tell what was happening. A time-expanded max flow can drive cars round a block instead of holding them: to the model it is the same, but on the map it looks like traffic. With no fire 165 of Edmonds-Karp's 400 routes and 320 of Ford-Fulkerson's drove such loops (findings.md, 2026-12-02). Replacing a loop by waiting keeps a max flow with the same cars out at every step and the same minimum cut (the tests check both), so only the display schedule changes; the solvers' own flows are unchanged, and E4's numbers are not affected. Undoing it is one flag, `UNLOOP` in the export |
| D18 | 2026-12-02 | The map's time view (issue #47) plays back **precomputed** scenarios: `experiments/export_app_timeline.py` solves E4's time-expanded network for no fire and two of E4's fires (east calm, west Santa Ana), each with **both** Ford-Fulkerson and Edmonds-Karp, and commits the six files (220–330 KB each). Queues are the holdover flow, and cars held where their next road is full or closed are drawn apart from the rest. The time-expanded minimum cut is drawn as the bottleneck | Each solve takes seconds, too slow for a click but cheap to export. A max flow on the time-expanded network doesn't prefer leaving early, so its waits depend on the solver: Ford-Fulkerson's flow holds up to 1,440 cars at intersections with no fire, Edmonds-Karp's at most 90 (findings.md, 2026-12-02). Showing both, and the cut that is the same for every max flow, keeps the map from presenting one schedule's slack as congestion |
| D17 | 2026-12-02 | E4's second supply scenario assumes **10 cars at each of the 785 homes** (7,850 cars). The assumption lives only in layer 2: `experiments/e4_fire_cost.py` passes it to `build_time_expanded`. Layer 1, `build_evacuation_network` and E1–E3 are unchanged and keep unlimited homes | Households aren't modelled (Q10), and H4's second bound, the cars at homes that can reach a shelter, only exists with a finite supply. 10 is an illustrative round number, not census data. It was chosen so that the total, 7,850, is below layer 1's rate × *T* from about 10 minutes on (45,600 cars/hour), so that within E4's horizons the households bound becomes the smaller of H4's two bounds and "approaches the smaller of the two" can be tested at all. The counts it gives are model output for that assumption. With real household data, replace it |
| D16 | 2026-12-02 | Layer 2's time-expanded network (issue #32) uses **45-second steps**, travel times rounded **up** to whole steps (at least one), and E4 solves horizons up to **24 minutes** with Ford-Fulkerson. At 24 minutes the pruned network has 19,505 nodes and 70,280 edges, and one max flow takes about 73 s | 45 s makes every road capacity in the snapshot (multiples of 800 cars/hour) a whole number of cars per step (10 per 800), so the rate × *T* bound loses nothing to rounding. A shorter step would make travel times more accurate (at 45 s, homes' shortest routes take a median 3.5 times as long as at the speed limit), but the max flow's time grows steeply with the number of steps: a trial at 45 s with horizons up to 36 minutes was stopped unfinished, and in another trial 90 s steps made the median route 6.9 times too long. Steps of at least one keep H4's bound exact (`analysis/time-expanded.md` section 4). Ford-Fulkerson was faster than Edmonds-Karp on every expanded network E4 solved |
| D15 | 2026-12-02 | The map app (layer 3) is a small FastAPI server (`app/server.py`, the `.[app]` extra with Uvicorn) serving one static page that uses MapLibre GL JS and deck.gl from a pinned CDN, with no JavaScript build step. The base map is OpenFreeMap's vector tiles. The page draws `results/app/network.json` from `experiments/export_app_data.py` and computes no flows, cuts or routes; car speed on screen is display-only. The fire plugs in at `/api/fire` and `fireLayers` once layer 2 merges | It is the planned stack (D7) at its smallest: FastAPI gives the fire its own endpoint with a parameter (the ignition point) later, while a static page with CDN libraries needs no Node tooling for anyone on the team or the professor. OpenFreeMap needs no API key, which a public repository can't hold; CARTO's basemaps now require one |
| D14 | 2026-12-01 | Supersedes D13's single-exit selection. E1–E3 use 785 reachable residential starting nodes and 33 boundary exit nodes identified through 47 directed outbound road connections. The shared evacuation network retains non-limiting artificial super-terminal edges. | This better implements D10's multiple-exit objective. The augmented network contains 876 nodes and 3,121 edges, with a baseline maximum flow of 45,600 cars/hour. The exits are provisional boundary destinations, not verified shelters. The study area includes parts of Santa Monica, and the baseline assumes unrestricted boundary discharge. |
| D13 | 2026-11-30 | E1–E3 use a shared residential-to-exit evacuation network. We connect 811 reachable residential starting nodes to a super-source (`s`) and one provisional candidate exit on Palisades Drive to a super-sink (`t`). Artificial terminal edges have sufficient capacity to avoid limiting flow and are excluded from road-closure and widening tests. | This applies D10's multi-origin modeling approach to the available Pacific Palisades data. The augmented network contains 876 nodes and 3,115 edges. The selected exit is provisional, and the resulting 1,600 cars/hour maximum flow is idealized model throughput, not a validated evacuation forecast. |
| D12 | 2026-11-09 | For the closure and widening what-ifs, **a road is one directed edge**: one direction of one road. A closure sets its capacity to 0; a widening adds one lane's capacity *δ* (from issue #10) to that direction only. Closing both directions of a two-way road at once is not part of layer 1. Defined in [analysis/problem.md](../analysis/problem.md#7-what-ifs) | It matches how `FlowNetwork` names roads (one id per direction), and it keeps the H2 and H3 arguments about single edges of a cut. Implemented this way in `src/evac/what_ifs.py` (issue #9, pull request #41) |
| D11 | 2026-10-31 | The submitted [proposal](../report/proposal/proposal.pdf) commits us to layer 1 with experiments E1–E3; the fire, the shortest-route comparison and the map app (E4, E5, layer 3) are stretch goals | It's what the course now grades us against. Its milestone owners: road data and capacities Juan, problem statement and proofs Abigail, max flow, min cut and what-ifs with tests Yevhen, E1–E3 Juan, report and slides Nicole, stretch goals everyone (dates in Q11) |
| D10 | 2026-10-31 | The model, as the proposal states it: intersections are nodes, each direction of a road is an edge, with a whole-number capacity in cars per hour from its lanes and road type (Highway Capacity Manual). Shelters sit where the roads leave the area. All homes join one source *s*, all shelters one sink *t*, by edges too large to ever limit the flow, so only real roads can be bottlenecks. Brute force checks every *s*–*t* cut on small graphs | Whole numbers make Ford-Fulkerson terminate; exits as shelters match an evacuation's goal of getting people out; the large *s* and *t* edges keep them out of the min cut |
| D9 | 2026-10-23 | Folders by deliverable: `analysis/`, `src/`, `tests/`, `experiments/`, `results/`, `data/`, `report/`, `app/`, with `docs/` for how we work | Most of the grade is the report and its evidence, so the writing and the results get first-class places beside the code, and every number traces from `experiments/` to `results/` to `report/` |
| D8 | 2026-10-23 | Python for all the code: 3.11 or newer, pytest, ruff. NetworkX only as a reference in tests, never in `src/` | The team agreed. Python's data and plotting libraries (OSMnx, matplotlib) fit the problem; the graded algorithms must be our own (AGENTS.md hard rule 3) |
| D7 | 2026-10-23 | Three layers, with the outline's baseline as the main deliverable (see *Scope*). Destinations are shelters | The baseline is what the outline grades; the fire and the app add to it without putting it at risk |
| D6 | 2026-10-23 | Topic 6, the Wildfire Evacuation Planner, chosen by the team | Supersedes D4's "language chosen with the topic": both are now chosen |
| D5 | 2026-10-20 | `test` is the default branch; `main` stays protected as the release branch. Supersedes the "default branch" part of D2 | GitHub only closes issues from `Closes #N`, uses new templates and targets new pull requests on the default branch. All of those should happen on `test` |
| D4 | 2026-10-20 | The language is chosen with the topic, not before | The best fit depends on the problem (libraries, timing accuracy, plotting). The repo was set up language-neutral |
| D3 | 2026-10-20 | No AI attribution lines in commits or pull requests; AI use is disclosed in the README's *AI usage* section | One honest disclosure in a place a grader reads, instead of noise in every commit. Teammate `Co-authored-by` stays allowed |
| D2 | 2026-10-20 | `main` is the default branch and protected (pull request from `test`, one approval, CI green). `test` takes reviewed pull requests, and direct commits only for small fixes | `main` always holds what we submitted. Small fixes shouldn't wait for a review |
| D1 | 2026-10-20 | The repository is public, under @Draganoider | Branch protection on a private repository needs a paid GitHub plan |

## Open questions

| # | Question | Who answers | Answer |
|---|---|---|---|
| Q1 | Which topic? | Team | **Topic 6** (D6), 2026-10-23. The comparison that informed it is [a dated snapshot](research/2026-10-20-topic-comparison.md) |
| Q2 | Which language? | Team | **Python** (D8), 2026-10-23 |
| Q3 | The three due dates | Project Lead, from Canvas | Proposal: 2026-10-31. Final report: 2026-12-11. Team formation: done, so its date no longer matters |
| Q4 | Does the course's AI policy accept our *AI usage* disclosure, or does it ask for more (per-assignment statements, logs)? | Project Lead, instructor | |
| Q5 | Is a public repository acceptable for this course while the semester runs? | Project Lead, instructor | |
| Q6 | Which textbook and pseudocode style does the course expect? | Algorithms Lead | **Answered 2026-10-22** from the lecture slides: Kleinberg and Tardos (main), Cormen et al. (second). Style in [course-conventions.md](llm-wiki/course-conventions.md) |
| Q7 | Are slides or a presentation required, or optional? | Project Lead, instructor | |
| Q8 | Where do we write the proposal and report together (Google Docs, Overleaf, Word)? | Report and Presentation Lead | The proposal was written in Google Docs. The report: not yet decided |
| Q9 | Network flow is taught last in the course. Who reads Kleinberg and Tardos chapter 7 first, and when? | Algorithms Lead | |
| Q10 | Where are the homes, and how many cars does each send? The proposal suggests US Census data and leaves the rest to the team | Experiments Lead, team | For Layer 1, intersections connected to residential roads represent potential evacuation origins. The updated model connects 785 reachable residential starting nodes to a super-source using non-limiting edges. These origins can reach at least one of the 33 modeled boundary exits. The study area includes parts of Santa Monica. Individual household counts and vehicle demand are not modeled; those require additional data. Implemented in the shared evacuation-network loader (D14). |
| Q11 | The proposal gives every milestone after it "done by 10/30/2026", before the proposal itself was due. What are the real dates? | Project Lead | |
