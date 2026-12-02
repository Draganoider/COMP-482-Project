"""The map app's server (layer 3, issue #37, plan D15).

One command, from the repository root, after `pip install -e ".[app]"`:

    python app/server.py

It serves the page in app/static/ and the data file that experiments/export_app_data.py writes
(results/app/network.json), generating that file first if it is missing or `--refresh` is given.
The server computes nothing itself: every number it sends comes from src/evac/ through the
export script, so the report's analysis covers everything the map shows (D7).

Layer 2 hook: `/api/fire` is where the fire model (issues #31-#33) will plug in. It answers 501
until then; see app/README.md, "Adding the fire".
"""

import argparse
import sys
import threading
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
sys.path.insert(0, str(ROOT))  # so `experiments` imports when run as a script

from experiments.export_app_data import OUTPUT, export  # noqa: E402

try:
    import uvicorn
    from fastapi import FastAPI
    from fastapi.responses import FileResponse, JSONResponse
    from fastapi.staticfiles import StaticFiles
except ModuleNotFoundError as exc:
    hint = 'install the app extra with pip install -e ".[app]"'
    raise SystemExit(f"{exc.name} is missing: {hint}") from None


def create_app(data_file: Path = OUTPUT) -> FastAPI:
    app = FastAPI(title="Wildfire Evacuation Planner map", docs_url=None, redoc_url=None)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")

    @app.get("/api/network")
    def network() -> FileResponse:
        """Roads, flows, the minimum cut, homes, exits and car routes (results/app/)."""
        return FileResponse(data_file, media_type="application/json")

    @app.get("/api/fire")
    def fire() -> JSONResponse:
        """Layer 2 hook: the fire's spread and the roads it closes, for a chosen ignition point.

        Not built yet. When layer 2 (#31-#33) merges, this reruns its fire model and the
        time-expanded max flow for the ignition point in the query, through an export function
        like experiments/export_app_data.py, and returns the same shape of data plus the fire.
        """
        return JSONResponse(
            {"detail": "The fire model (layer 2, issues #31-#33) is not in the app yet."},
            status_code=501,
        )

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Start the evacuation map app.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--refresh", action="store_true", help="rerun the export first")
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    args = parser.parse_args(argv)

    if args.refresh or not OUTPUT.exists():
        print("Running experiments/export_app_data.py ...")
        export()
    url = f"http://{args.host}:{args.port}/"
    print(f"Map app at {url} (Ctrl+C to stop)")
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, [url]).start()
    uvicorn.run(create_app(), host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
