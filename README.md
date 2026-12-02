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

You need Python 3.11 or newer, Git, and for the shortcuts in the docs the
[GitHub CLI](https://cli.github.com/) (`gh auth login`).

```bash
gh repo clone Draganoider/COMP-482-Project
cd COMP-482-Project
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

You're on `test`, the default branch, where all work happens. `main` holds what we submitted.

## Running the experiments

Every experiment runs with one command and writes its tables and plots to `results/`.

| Experiment | What it shows | Command | Writes |
|---|---|---|---|
| Road Data Download | Downloads OpenStreetMap data for regenerating the network; E1–E3 use the committed snapshot | `python experiments/fetch_roads.py` | `data/raw/palisades_roads.graphml` |
| E1: Maximum Flow | Compares Ford-Fulkerson and Edmonds-Karp | `python experiments/e1_max_flow.py` | `results/e1/` |
| E2: Road Closures | Finds roads that cause the biggest loss in maximum flow when closed | `python experiments/e2_road_closures.py` | `results/e2/` |
| E3: Road Widening | Compares widening individual roads with minimum-cut predictions | `python experiments/e3_best_road_to_widen.py` | `results/e3/` |
| E4: Fire Cost | Cars that reach a shelter within *T* with and without a spreading fire, against layer 1's rate × *T* (H4). Takes about 15 minutes | `python experiments/e4_fire_cost.py` | `results/e4/` |
| Road-Capacity Sensitivity | Compares alternative road-capacity assumptions | `python experiments/capacity_sensitivity.py` | `results/capacity_sensitivity.csv` |
| Exit-Corridor Sensitivity | Evaluates Palisades Drive corridor capacities | `python experiments/exit_corridor_sensitivity.py` | `results/exit_corridor_sensitivity.csv` |
| Outbound-Capacity Sensitivity | Evaluates limited discharge at boundary exits | `python experiments/outbound_capacity_sensitivity.py` | `results/outbound_capacity_sensitivity.csv` |
| Map App Data | Decomposes the baseline max flow into home-to-exit routes and exports roads, flows, the minimum cut and the routes for the map app | `python experiments/export_app_data.py` | `results/app/network.json` |

The current evacuation model connects 785 reachable residential origins to 33
boundary exit nodes identified through 47 outbound road connections. E1–E3
use the committed road-network snapshot at `data/palisades_roads_snapshot.graphml`.

The study area includes parts of Santa Monica. Road capacities are estimated,
and boundary exits are not verified safe evacuation destinations.

See [experiments/README.md](experiments/README.md) for methodology, results,
and limitations.


## The map app

Layer 3: a map of the max flow on the real network, with roads coloured by flow, the min-cut
roads highlighted and cars moving along the decomposed routes. It only shows what `src/evac/`
computes. One command, after `pip install -e ".[app]"`:

```bash
python app/server.py              # opens http://127.0.0.1:8000/
```

[app/README.md](app/README.md) has the details and screenshots.

## Tests

```bash
pytest          # correctness tests, including brute-force cross-checks
ruff check .    # style; add --fix to correct most findings
```

CI runs both on every pull request, plus the repository checks (secrets, large files, broken doc
links, attribution lines).

## AI usage

We use AI coding assistants while working on this project, and say so here rather than in each
commit. How we use them:

- **Tools:** *to be filled in by each member* (for example Claude Code, GitHub Copilot, ChatGPT).
- **What for:** drafting and refactoring code, writing tests, setting up the repository and its
  documentation, and reviewing pull requests.
- **What stays ours:** choosing the problem and the algorithms, the correctness proofs and runtime
  analysis, the experiments and every number in the report. Every measured result comes from
  running the code in this repository; none is generated by a model.
- **Review:** every change, whoever or whatever drafted it, is read and approved by a team member
  before it reaches `main`.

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
