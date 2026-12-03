# Wildfire Evacuation Planner

The COMP 482 (Algorithms) group project at CSUN, Fall 2026. How many cars per hour can a Los
Angeles neighbourhood's roads move to shelters, and which roads hold everyone back? We answer it
with max flow and min cut on a real road network, prove the algorithms correct, and check the
analysis with experiments. Then we add a fire that closes roads as it spreads, and a map app for
the demo.

- **Working in this repo:** [CONTRIBUTING.md](CONTRIBUTING.md) for the short version,
  [AGENTS.md](AGENTS.md) for the full rules, [REVIEWING.md](REVIEWING.md) for reviewing a pull
  request
- **Scope, deadlines and decisions:** [docs/plan.md](docs/plan.md)
- **What's graded:** [docs/assignments/project-outline.md](docs/assignments/project-outline.md)
- **The proposal and the report:** [report/](report/README.md)
- **Everything else written down:** [docs/](docs/README.md)
- **What changed:** [CHANGELOG.md](CHANGELOG.md)

## Team

| Name | GitHub | Role |
|---|---|---|
| May Thu Soe Moe | [@msoemoe18](https://github.com/msoemoe18) | Project Lead: meetings, deadlines, submissions |
| Abigail Artiga | [@aartigapo](https://github.com/aartigapo) | Algorithms Lead: problem statement, pseudocode, proofs, runtime analysis |
| Yevhen Mishchenko | [@Draganoider](https://github.com/Draganoider) | Implementation Lead: code structure, testing, this README |
| Juan Razo | [@JuanRazoCS1](https://github.com/JuanRazoCS1) | Experiments Lead: datasets, experiment scripts, plots |
| Nicole Uribe | [@nicolebonillaa](https://github.com/nicolebonillaa) | Report and Presentation Lead: report, editing, slides |

Everyone codes and everyone writes; the roles say who coordinates what. Fix your own row if your
name is missing or wrong.

## Setup

You need Python 3.11 or newer (`python --version`), Git, and for the shortcuts in the docs the
[GitHub CLI](https://cli.github.com/) (`gh auth login`). Plain `git clone` works too if you don't
have `gh`.

On Windows, in PowerShell:

```powershell
gh repo clone Draganoider/COMP-482-Project    # or: git clone https://github.com/Draganoider/COMP-482-Project.git
cd COMP-482-Project
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

If `Activate.ps1` fails with *running scripts is disabled on this system*, allow local scripts for
your user once with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, then activate again.

On macOS or Linux:

```bash
gh repo clone Draganoider/COMP-482-Project    # or: git clone https://github.com/Draganoider/COMP-482-Project.git
cd COMP-482-Project
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

The install pulls in OSMnx, GeoPandas, matplotlib and scikit-learn, so the first one takes a few
minutes. Activate the environment again in every new terminal before running anything below.

You're on `test`, the default branch, where all work happens. `main` holds what we submitted.

## Running the experiments

Every experiment runs with one command **from the repository root**, with the environment
activated, and writes its tables and plots to `results/`. Most scripts use paths relative to the
root: run from inside `experiments/`, they write a stray `experiments/results/` instead. Inputs
are fixed (the committed road snapshot, fixed seeds), so a rerun writes the same values; only
E1's times change from machine to machine.

| Experiment | What it shows | Command | Writes | Time |
|---|---|---|---|---|
| Road Data Download | Downloads OpenStreetMap data for regenerating the network; E1–E3 use the committed snapshot | `python experiments/fetch_roads.py` | `data/raw/palisades_roads.graphml` | 9 min |
| E1: Maximum Flow | Compares Ford-Fulkerson and Edmonds-Karp | `python experiments/e1_max_flow.py` | `results/e1/`: four CSVs and three plots | 4 min |
| E2: Road Closures | Finds roads that cause the biggest loss in maximum flow when closed | `python experiments/e2_road_closures.py` | `results/e2/`: a CSV and a plot | 4 min |
| E3: Road Widening | Compares widening individual roads with minimum-cut predictions | `python experiments/e3_best_road_to_widen.py` | `results/e3/`: two CSVs and a plot | 2.5 min |
| E4: Fire Cost | Cars that reach a shelter within *T* with and without a spreading fire, against layer 1's rate × *T* (H4) | `python experiments/e4_fire_cost.py` | `results/e4/`: four CSVs and two plots | about 15 min (from the E4 run, not the fresh-clone run) |
| Road-Capacity Sensitivity | Compares alternative road-capacity assumptions | `python experiments/capacity_sensitivity.py` | `results/capacity_sensitivity.csv` | seconds |
| Exit-Corridor Sensitivity | Evaluates Palisades Drive corridor capacities | `python experiments/exit_corridor_sensitivity.py` | `results/exit_corridor_sensitivity.csv` | seconds |
| Outbound-Capacity Sensitivity | Evaluates limited discharge at boundary exits | `python experiments/outbound_capacity_sensitivity.py` | `results/outbound_capacity_sensitivity.csv` | seconds |
| Map App Data | Decomposes the baseline max flow into home-to-exit routes and exports roads, flows, the minimum cut and the routes for the map app | `python experiments/export_app_data.py` | `results/app/network.json` | seconds |
| Map App Timeline | E4's time-expanded max flow, step by step, for no fire and two fires, each solved by Ford-Fulkerson and Edmonds-Karp: cars on each road, cars waiting at each intersection (with any loop a route drives drawn as waiting, D19), the time-expanded minimum cut, timed car routes, the fire and a "what's happening" line per step, for the map's time view | `python experiments/export_app_timeline.py` | `results/app/timeline_*.json` (six files) and `results/app/timelines.json` | 1 min (not from the fresh-clone run) |

Times are from one fresh-clone run on a Windows 11 laptop (the 2026-12-02 entry in
[findings.md](docs/llm-wiki/findings.md)); expect the same order of magnitude elsewhere.

- **The road download needs internet** and is the slow one: it downloads the area twice (3 km
  and 3.5 km around the centre) from the public Overpass server. It never touches the committed
  snapshot. If the server is busy, point it at another one or give it longer with the
  `OVERPASS_URL`, `OVERPASS_TIMEOUT` (seconds per request, default 180) and `OVERPASS_DEADLINE`
  (seconds per download, default 600) environment variables.
- **On Windows, `git status` shows the result CSVs as modified after a rerun** even when nothing
  changed: Python's `csv` module writes CRLF line endings, and git stores LF. Check with
  `git diff --ignore-cr-at-eol`; only E1's timing columns and `e1_max_flow.png` should differ.

The current evacuation model connects 785 reachable residential origins to 33
boundary exit nodes identified through 47 outbound road connections. E1–E3
use the committed road-network snapshot at `data/palisades_roads_snapshot.graphml`.

The study area includes parts of Santa Monica. Road capacities are estimated,
and boundary exits are not verified safe evacuation destinations.

See [experiments/README.md](experiments/README.md) for methodology, results,
and limitations.


## The map app

Layer 3: a map of the max flow on the real network, with roads coloured by flow, the min-cut
roads highlighted and cars moving along the decomposed routes; and, in its second view, the
evacuation over time on layer 2's time-expanded network, with cars leaving the homes, queues at
intersections, full roads and E4's fires, on a time slider. It only shows what `src/evac/`
computes. One command, after `pip install -e ".[app]"`:

```bash
python app/server.py              # opens http://127.0.0.1:8000/
```

[app/README.md](app/README.md) has the details and screenshots.

## Tests

From the repository root, with the environment activated:

```bash
pytest          # correctness tests, including brute-force cross-checks
ruff check .    # style; add --fix to correct most findings
```

The whole suite takes under a minute, and the tests need no internet: the road-network tests read
the committed snapshot in `data/`.

CI runs both on every pull request, plus the repository checks (secrets, large files, broken doc
links, attribution lines).

## AI usage

We use AI coding assistants while working on this project, and say so here rather than in each
commit. How we use them:

- **Tools:** Claude Code and OpenAI Codex (@Draganoider: repository setup, code, documentation,
  pull request reviews, the fresh-clone reproducibility check of issue #29, and the stretch goals:
  the map app, #36, #37, #47 and #49, the fire model, #31 to #33, and the first draft of the
  final report, `report/final/report.md`). *Other members: add the tools you used
  and what for.*
- **What for:** drafting and refactoring code and tests, setting up the repository and its
  documentation, drafting analysis pages (pseudocode, correctness arguments and running times,
  for example `analysis/fire-spread.md` and `analysis/time-expanded.md`), running experiments
  (E4, and the reruns that check E1 to E3 reproduce), and reviewing pull requests.
- **What stays ours:** choosing the problem, the model and the algorithms, deciding what each
  experiment tests, and the report's conclusions. Every analysis page an AI drafted is marked as a
  draft until the Algorithms Lead has checked its proofs.
- **Numbers:** every measured result comes from running the code in this repository, recorded in
  [findings.md](docs/llm-wiki/findings.md) with its command, machine and commit; none is written by
  a model.
- **Review:** every change, whoever or whatever drafted it, is read and approved by a team member
  before it reaches `main`.

Whether the course's AI policy accepts this disclosure or asks for more (per-assignment statements,
logs) is still open: question Q4 in the [plan](docs/plan.md#open-questions). This section changes
when it's answered.

## Project layout

```
analysis/        problem statement, pseudocode, proofs, runtime analysis
src/evac/        the algorithms (Python package)
tests/           correctness tests, brute-force cross-checks
experiments/     one script per experiment, one command each
results/         tables and plots the experiments write
data/            road network, shelters, households (large downloads stay out of git)
report/          proposal and final report: outlines, figures, submitted PDFs
app/             the map app, for the demo (built last)
docs/            how we work: plan, assignment summary, llm-wiki, references
```

Every number in the report comes from a script in `experiments/`, lands in `results/`, and appears
in `report/`. [AGENTS.md](AGENTS.md#repo-layout) has who owns each folder.
