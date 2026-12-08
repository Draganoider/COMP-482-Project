# Changelog

Every notable change to the project. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Instead of version numbers, sections are
named after the submissions: `proposal` and `final`.

How it's kept (see [AGENTS.md](AGENTS.md#working-conventions)):

- Every notable change adds a line under **Unreleased** in the same pull request, in one of these
  sections: Added, Changed, Fixed, Removed.
- Start the line with the area when it isn't obvious: **algorithms**, **tests**, **experiments**,
  **data**, **docs**, **report**, **repo**.
- **End the line with the author's GitHub handle** (several for pair work). The report's
  contributions section is written from this file.
- Submitting a phase (the `test` → `main` pull request) renames **Unreleased** to the phase and
  date, tags `main`, and starts a new empty **Unreleased**.

What is still to do is in the issue tracker and the [plan](docs/plan.md#status), not here.

## [Unreleased]

### Added

- **report:** a full first draft of the final report, `report/final/report.md`, written from `analysis/`, `findings.md`, `results/`, this changelog and `docs/references.md`, for each section's owner to check and rewrite (issues #23–#27); `python report/final/build_report.py` builds its PDF (12 pages) with the new `.[report]` extra. @Draganoider
- **app:** the map's "Over time (layer 2)" view (issue #47): a time slider with play and pause over E4's 24-minute horizon in 45 s steps, a scenario picker (no fire, east calm, west Santa Ana) and a schedule picker (Ford-Fulkerson, Edmonds-Karp), showing cars moving along their timed routes from the homes, queues at intersections (red where the next road is full or closed), each road's fill per step, the time-expanded minimum cut, the fire and the roads it closes. `experiments/export_app_timeline.py` writes the data into `results/app/timeline_*.json`, with tests that the queues, road flows and cars out add up to the max flow at every step. `build_time_expanded` now records which road and step each road copy belongs to (`TimeExpanded.road_copy_of`). Layer 1's view is unchanged. @Draganoider
- **tests:** `tests/test_layer1_results.py` recomputes layer 1's baseline max flow (both algorithms) and min cut on the committed road snapshot and checks them against the committed E1–E3 and map results, so the layer 2 and 3 extensions can't silently change a number the report uses. @Draganoider
- **app:** the map app (layer 3, issue #37, D15): `python app/server.py` serves a MapLibre and
  deck.gl map of the real network with roads coloured by flow and capacity, the minimum-cut
  roads highlighted, the homes and exits, and cars moving along the decomposed routes, all read
  from `results/app/network.json`; the `.[app]` extra adds FastAPI and Uvicorn, and `/api/fire`
  is the documented hook for layer 2's fire. @Draganoider
- **algorithms:** `src/evac/decompose.py`, flow decomposition into *s*–*t* paths (Kleinberg and Tardos 7.1) in O(*VE*), removing and reporting any flow cycles, with tests that the paths add back up to every road's flow and to the max flow on random networks; the draft analysis is `analysis/max-flow.md` section 5 (issue #36). @Draganoider
- **experiments:** `experiments/export_app_data.py` writes the real network's roads, capacities, Edmonds-Karp flows, minimum-cut roads, homes, exits and decomposed car routes to `results/app/network.json` for the map app (issue #36). @Draganoider
- **experiments:** added `experiments/evacuation_network.py`, a shared residential-to-exit evacuation-network builder used by E1–E3. The model connects the reachable residential starting nodes to the boundary exits through artificial super-terminals. @JuanRazoCS1
- **experiments:** added outbound boundary-capacity sensitivity analysis using preserved outbound road connections. @JuanRazoCS1
- **tests:** added eight regression tests covering boundary-crossing detection, multiple-exit network construction, signalized exits, and the committed road-network snapshot. @JuanRazoCS1
- **tests:** added automated tests for evacuation-network construction, reachable residential origins, missing exits, and unreachable residential nodes. @JuanRazoCS1
- **docs:** `analysis/problem.md`, the precise problem for layer 1 (issue #14): the input
  network, flows and cuts in Kleinberg and Tardos notation, what counts as a correct answer, why
  the super-source and super-sink edges are never in a minimum cut, the brute-force checker's
  pseudocode, the closure and widening what-ifs with a road as one direction (D12), a worked
  example, and what the model leaves out. @aartigapo
- **docs:** `analysis/max-flow.md`: pseudocode, correctness proofs and running times for
  Ford-Fulkerson and Edmonds-Karp (issue #15). @aartigapo
- **docs:** `analysis/min-cut.md`: the max-flow min-cut theorem, finding the cut from the
  residual graph, the closure and widening facts behind H2 and H3 with counterexamples, and the
  what-ifs' running time (issue #16). @aartigapo
- **algorithms:** `FlowNetwork` in `src/evac/network.py`, the network layer 1 runs on (D10): roads
  with whole-number capacities and their own ids, parallel roads allowed, paired reverse residual
  edges kept in step by `push`, and `with_super_terminals` joining homes to *s* and shelters to *t*
  by marked edges larger than all road capacity together. `random_network` in
  `src/evac/generators.py` makes seeded random networks; the tests share a NetworkX conversion
  and 1,000 random networks from `tests/conftest.py`. @Draganoider
- **algorithms:** Ford-Fulkerson max flow using iterative DFS on residual edges, with shared
  per-edge flow and search counters and correctness tests against NetworkX and small cuts. @nicolebonillaa
- **algorithms:** Edmonds-Karp max flow in `src/evac/edmonds_karp.py`: BFS finds a shortest
  augmenting path each time, and it returns the shared `MaxFlowResult` with the same counters as
  Ford-Fulkerson. Tests cover disconnected networks, zero-capacity roads, reverse residual edges,
  shortest augmenting paths and 1,000 seeded networks against NetworkX. @msoemoe18
- **algorithms:** Minimum cut in `src/evac/min_cut.py`, found by a BFS on the residual graph after
  max flow, with a brute-force checker in `tests/brute_force.py`. Tests cover disconnected
  networks, zero-capacity roads, super-terminal edges, and 1,000 seeded random networks comparing
  the cut with Ford-Fulkerson, Edmonds-Karp and brute force. @msoemoe18
- **algorithms:** Implemented road-closure and road-widening what-if calculations in
  `src/evac/what_ifs.py`, using independent network copies and maximum-flow re-solves. Added
  input validation, hand-checked H2 and H3 examples, tests with Ford-Fulkerson and Edmonds-Karp,
  and randomized comparisons against NetworkX. @msoemoe18
- **algorithms:** the fire model in `src/evac/fire.py` (issue #31, layer 2): fire arrival times
  over a grid of map cells by Dijkstra's algorithm with our own binary heap (counting inserts,
  extract-mins and decrease-keys), a cosine wind model for spread times, and each road's closing
  time from the cells its geometry passes through. Tested against Bellman-Ford on 300 random grids
  and winds; drafted `analysis/fire-spread.md` for the Algorithms Lead to check. @Draganoider
- **algorithms:** the time-expanded network in `src/evac/time_expanded.py` (issue #32, layer 2):
  one copy of the road network per time step as a `FlowNetwork`, travel times in whole steps
  from road length and speed, holdover edges, roads and intersections dropped once the fire
  reaches them, optional supplies per home, and pruning of nodes no car can use; solved by our own
  Ford-Fulkerson or Edmonds-Karp. Tested against NetworkX on the same expanded networks, with the
  hand-checked case and H4's no-fire bound; drafted `analysis/time-expanded.md`, and credited Ford
  and Fulkerson's temporally repeated flows and Borgwardt et al. in `docs/references.md`.
  @Draganoider
- **experiments:** E4 in `experiments/e4_fire_cost.py` (issue #33): cars that reach a shelter by
  *T* on the Pacific Palisades network, with no fire and with fires from three fixed ignition
  points under calm and Santa Ana winds, against layer 1's rate × *T* and the homes that can reach
  a shelter; tables and plots in `results/e4/`, and H4's verdict (partly supported) in
  `findings.md`. Decision D16 records the 45-second step and the 24-minute horizon. @Draganoider
- **report:** drafted the Results and Discussion section for the final report,
  covering the Pacific Palisades dataset, E1 algorithm comparisons, E2 road
  closures, E3 road widening, hypotheses H1–H3, and model limitations.
  Updated `docs/llm-wiki/findings.md` with verified experiment results.
  @JuanRazoCS1

### Changed

- **report:** the report's plots are vector SVGs (`plot_e1.py`, `plot_e2.py`, `plot_e3.py` and the new `e4_fire_cost.py --plot-only` write an SVG beside each PNG, redrawn from the committed CSVs; the PNGs are unchanged), and the map figure is a new 2560 × 1520 screenshot on the light base map (`report/final/figures/map-overview.png`, taken with the app's new `?basemap=light`), so the figures stay sharp in the PDF. @Draganoider
- **report:** the final report draft takes in the team's Google Docs edits (May's rewritten introduction, the contributions paragraph and table, the instructor's name, one strengths sentence), and its PDF is set in Times New Roman throughout, code excepted. @Draganoider
- **app:** the map's "Over time (layer 2)" view plays smoothly and tells its story (issue #49, D19): counts, jam circles, exit sizes and road colours are interpolated between the 45 s steps for display and cars drive at an even pace between waits; the default view shows only cars, jams (red, cars waiting for a full road), exits that flash as cars leave and homes, with a four-item legend, Edmonds-Karp's schedule and a 24× speed; a big clock, an *X of 7,850 cars out* bar, a "what's happening now" line written per step by the export (the biggest jam with its road name, the first cars out, main roads the fire closes) and a clickable stacked chart of cars at home, driving, waiting and out; a smoothly growing fire with roads turning red as they close; busy roads (cars on a road, not entering it), the minimum cut, schedule slack and the schedule picker under *More layers*. `experiments/export_app_timeline.py` now draws every loop a route drives as waiting where it starts, which keeps the same cars out at every step and the same minimum cut (tested), and writes per-step exit arrivals, the road each jammed car waits for and the story lines. @Draganoider
- **docs:** the README now takes a newcomer from a fresh clone to the results (issue #29):
  separate Windows and macOS/Linux setup, the PowerShell execution-policy fix, run everything
  from the repository root, how long each experiment takes, the Overpass settings for the road
  download, the CRLF noise in `git status` on Windows, and the *AI usage* section filled in for
  @Draganoider with plan question Q4 still open. A fresh-clone rerun of every experiment, which
  reproduced every recorded value, is in `findings.md`. @Draganoider
- **experiments:** expanded the Pacific Palisades evacuation model from one provisional exit to 33 boundary exit nodes identified through 47 outbound connections. Reran E1–E3 and sensitivity experiments, reevaluated H2 and H3, and updated the documentation and final report. @JuanRazoCS1
- **experiments:** expanded E1 benchmarking to 54 synthetic network configurations spanning six network sizes (30–3,000 nodes), three random seeds, three capacity settings, and five repetitions per algorithm, totaling 540 algorithm executions. Added normalized edge-scan measurements. @JuanRazoCS1
- **experiments:** updated E1–E3 to use the shared evacuation model, regenerated experiment results, and documented road-capacity assumptions. @JuanRazoCS1
- **docs:** updated `docs/plan.md`, `AGENTS.md`, `experiments/README.md`, and `docs/llm-wiki/findings.md` to reflect the revised evacuation model and verified results. @JuanRazoCS1
- **report:** revised the Results and Discussion draft using the expanded benchmarks and updated E2/E3 results. @JuanRazoCS1
- **docs:** `CONTRIBUTING.md` points to the project board and says which card moves are by hand
  (*In progress*) and which happen on their own. @Draganoider
- **docs:** the proposal is submitted: the plan marks Phase 2 done and records the model it commits
  to (D10) and the milestones (D11), with new open questions on where the homes are (Q10) and the
  milestone dates (Q11). `AGENTS.md`'s *Current state*, the proposal checklist and the team tables
  (Nicole's surname) match it, and the sources it cites are in `docs/references.md`. @Draganoider

- **docs:** `AGENTS.md` gains a *Where knowledge lives* table (plan, changelog, llm-wiki) and a
  *Lessons* section, and says a feature brings its own changelog line, wiki update and finding in
  its pull request; the PR template asks for the finding or a reason. The llm-wiki index says what
  goes where, the docs map lists the changelog, and the setup and benchmarking pages no longer wait
  for a language. The unlinked copy of `/check` in `.agents/skills/` is gone. @Draganoider
- **repo:** pull requests merge with a merge commit, so each branch stays visible in the history;
  squash and rebase merging are off. @Draganoider
- **docs:** the proposal and report checklists moved from `docs/` to `report/`; the topic
  comparison is now a dated snapshot in `docs/research/`. @Draganoider
- **repo:** `test` is now the default branch, so `Closes #N` closes issues on merge into `test` and
  new pull requests target it; `main` stays protected as the release branch (plan D5). @Draganoider

### Added

- **report:** the submitted proposal, `report/proposal/proposal.pdf`. @Draganoider

- **report:** a proposal skeleton in `report/proposal/skeleton.md`: each section with its owner,
  length and the points already agreed, for the Report and Presentation Lead to hand out.
  @Draganoider
- **repo:** the folders for each deliverable (`analysis/`, `src/evac/`, `tests/`, `experiments/`,
  `results/`, `data/`, `report/`, `app/`), each with a README saying what goes in it and who owns
  it; the Python package with `pyproject.toml`, pytest and ruff; a CI job that runs both; a test
  that fails if `src/` ever imports NetworkX. @Draganoider
- **docs:** the team's decisions (topic 6, three layers with the outline's baseline as the main
  deliverable, Python), the roles, the scope and experiments E1–E5 in `docs/plan.md`, and their
  hypotheses in `findings.md`. @Draganoider
- **docs:** the course's textbooks, syllabus order and proof style, checked against the lecture
  slides, in `course-conventions.md` and `references.md` (plan Q6 answered). Network flow is taught
  last, so a flow-based project learns it from the textbook first. @Draganoider
- **repo:** the repository and its conventions: `AGENTS.md` as the single rule file for people and
  AI agents, contributing and reviewing guides, pull request and issue templates, CI hygiene checks,
  `main` protected with `test` as the working branch, shared Claude Code settings and commands.
  @Draganoider
- **docs:** the plan, a summary of the project outline, the llm-wiki (benchmarking method, course
  conventions, findings), proposal and report checklists, and a comparison of the candidate topics
  from the implementation side. @Draganoider
