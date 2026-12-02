"""The map app's server (layer 3, issue #37, plan D15).

One command, from the repository root, after `pip install -e ".[app]"`:

    python app/server.py

It serves the page in app/static/ and the data files the export scripts write: layer 1's max
flow from experiments/export_app_data.py (results/app/network.json), and the evacuation over
time with layer 2's time-expanded network and fire from experiments/export_app_timeline.py
(results/app/timeline_*.json, issue #47). It generates a missing file first, and reruns both
exports when `--refresh` is given. The server computes nothing itself: every number it sends
comes from src/evac/ through the export scripts, so the report's analysis covers everything the
map shows (D7).

`/api/fire`, a fire from an ignition point chosen on the map, is not built: it answers 501. The
fires on the map are E4's, precomputed by the timeline export (app/README.md, "The fire").
"""

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
sys.path.insert(0, str(ROOT))  # so `experiments` imports when run as a script

from experiments import export_app_timeline as timeline_export  # noqa: E402
from experiments.export_app_data import OUTPUT, export  # noqa: E402

try:
    import uvicorn
    from fastapi import FastAPI
    from fastapi.responses import FileResponse, JSONResponse
    from fastapi.staticfiles import StaticFiles
except ModuleNotFoundError as exc:
    hint = 'install the app extra with pip install -e ".[app]"'
    raise SystemExit(f"{exc.name} is missing: {hint}") from None


def timeline_files_missing(output_dir: Path = timeline_export.OUTPUT_DIR) -> bool:
    """True if the timeline index or any timeline file is missing."""
    names = [
        timeline_export.scenario_file(scenario, solver, output_dir)
        for scenario in timeline_export.SCENARIOS
        for solver in timeline_export.SOLVERS
    ]
    return not (Path(output_dir) / timeline_export.INDEX).exists() or not all(
        p.exists() for p in names
    )


def create_app(
    data_file: Path = OUTPUT, timeline_dir: Path = timeline_export.OUTPUT_DIR
) -> FastAPI:
    app = FastAPI(title="Wildfire Evacuation Planner map", docs_url=None, redoc_url=None)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/network")
    def network() -> FileResponse:
        """Roads, flows, the minimum cut, homes, exits and car routes (results/app/)."""
        return FileResponse(data_file, media_type="application/json")

    @app.get("/api/timelines")
    def timelines() -> FileResponse:
        """The exported scenarios of the evacuation over time (results/app/timelines.json)."""
        return FileResponse(
            Path(timeline_dir) / timeline_export.INDEX, media_type="application/json"
        )

    @app.get("/api/timeline/{scenario}/{solver}")
    def timeline(scenario: str, solver: str):
        """One scenario over time: per-step flows, queues, the minimum cut, routes and fire."""
        if scenario not in timeline_export.SCENARIOS or solver not in timeline_export.SOLVERS:
            return JSONResponse({"detail": "no such scenario"}, status_code=404)
        path = timeline_export.scenario_file(scenario, solver, timeline_dir)
        if not path.exists():
            return JSONResponse({"detail": "not exported; run --refresh"}, status_code=404)
        return FileResponse(path, media_type="application/json")

    @app.get("/api/fire")
    def fire() -> JSONResponse:
        """A fire from an ignition point chosen on the map: not built.

        The map shows E4's fires, precomputed by experiments/export_app_timeline.py. Building
        this would rerun that export's solve for the point in the query (about ten seconds).
        """
        return JSONResponse(
            {
                "detail": "Choosing an ignition point is not built; the map's fires are E4's, "
                "from /api/timelines."
            },
            status_code=501,
        )

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Start the evacuation map app.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--refresh", action="store_true", help="rerun both exports first")
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    args = parser.parse_args(argv)

    if args.refresh or not OUTPUT.exists():
        print("Running experiments/export_app_data.py ...")
        export()
    if args.refresh or timeline_files_missing():
        print("Running experiments/export_app_timeline.py (about a minute) ...")
        timeline_export.export()
    url = f"http://{args.host}:{args.port}/"
    print(f"Map app at {url} (Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(create_app(), host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
