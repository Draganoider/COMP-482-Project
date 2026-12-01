# Data

The inputs: the road network, the shelters and the households. Owner: the Experiments Lead.

| Data | Source | How we get it | Where |
|---|---|---|---|
| Pacific Palisades road network, with lanes and road types | OpenStreetMap, through OSMnx | `experiments/fetch_roads.py` downloads and processes the road data | `data/raw/palisades_roads.graphml` (gitignored); reproducible snapshot at `data/palisades_roads_snapshot.graphml` |
| Road capacity per lane | Illustrative baseline of 800 vehicles/hour per directional lane | Assigned using `experiments/road_capacity.py`; methodology and sensitivity analysis documented separately | `docs/references.md` and `docs/llm-wiki/findings.md` |
| Shelters | To decide: real shelter sites or the network's exits | | |
| Households per area | US Census blocks | | |
| Synthetic networks for scaling | Our own seeded generator | In `src/evac/` | Generated, never stored |

Every source gets a line in [docs/references.md](../docs/references.md), with its licence, in the
same pull request that brings it in. OpenStreetMap data is © OpenStreetMap contributors, under the
ODbL, which requires that credit.


## Reproducible road-network snapshot

The committed Pacific Palisades network contains 874 nodes and 2,303
directed edges. E1-E3 use this snapshot without requiring a live
Overpass connection.

On December 1, 2026, the committed snapshot was verified to be
byte-for-byte identical to the original local road-network file.

SHA-256 checksum:

`6fc23faf0a305df6d38fe2242ff4481500fee879da1da224db9dce8f3c6ea184`

To verify the snapshot:

    shasum -a 256 data/palisades_roads_snapshot.graphml

## Live download verification

On December 1, 2026, live Overpass requests were tested using the
default and alternative endpoints. Requests timed out, including
direct HTTP GET and POST requests outside OSMnx.

A small-area download through the OpenStreetMap API succeeded.
The downloaded XML was imported into OSMnx, filtered to selected
drivable road classifications, and simplified into a directed
graph containing 13 nodes and 22 edges with one weakly connected
component.

This confirms small-area live OpenStreetMap retrieval and preliminary
processing, but does not establish equivalence to the full Overpass
download pipeline.

The existing Overpass implementation is retained. Live Overpass
retrieval remains unverified, while the committed snapshot allows
the existing experiments to run independently of external services.


## Overpass configuration and failure handling

The road download script supports three environment variables:

- `OVERPASS_URL`: Overpass API endpoint.
  Default: `https://overpass-api.de/api`.
- `OVERPASS_TIMEOUT`: Positive integer request timeout in seconds.
  Default: 180 seconds.
- `OVERPASS_DEADLINE`: Positive integer subprocess deadline in seconds.
  Default: 600 seconds per graph download.

Example with a custom timeout:

    OVERPASS_TIMEOUT=120 python experiments/fetch_roads.py

For connection errors and request timeouts, the downloader makes
up to three attempts with exponential backoff of 10 and 20 seconds.

If all three attempts fail, the downloader raises an error explaining
that E1-E3 can still run using the committed road-network snapshot.

OSMnx's internal HTTP 429 and 504 retry behavior remains unchanged.
Both road downloads now execute in separate subprocesses with a
configurable deadline. If the deadline expires, the subprocess is
terminated and offline snapshot instructions are provided.

Example with a custom overall deadline:

    OVERPASS_DEADLINE=300 python experiments/fetch_roads.py

The deadline applies separately to the 3,000-meter and 3,500-meter
download subprocesses, not to the entire script.

Automated tests in `tests/test_fetch_roads.py` verify successful
downloads, recovery from simulated connection failures, retry limits,
and offline snapshot guidance without contacting Overpass.

These tests verify failure handling, not live server availability.
