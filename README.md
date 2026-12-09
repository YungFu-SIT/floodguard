# FloodWatch SG — Python hackathon prototype

Local Python web application, with a Google Maps browser UI. The backend uses Python, SQLite and Pillow for procedural camera scenes; no web framework or database server is required. Python 3.10+ recommended.

## Start on Windows (PowerShell)

```powershell
cd FloodWatch_V5
py -m pip install -r requirements.txt
py -m pytest -q
py app.py
```

Open http://127.0.0.1:8000 in Chrome. On macOS/Linux use `python3` instead of `py`. Stop with Ctrl+C. Pillow is needed at runtime; pytest is needed only for tests.

## Enable the full Google map and routing

1. In https://console.cloud.google.com/ create/select a project and enable billing.
2. Enable **Maps JavaScript API** and **Routes API**.
3. Create a browser API key; restrict its APIs to the two above and its websites to `http://127.0.0.1:8000/*` (and `http://localhost:8000/*` if needed). Set usage quotas and billing alerts. The browser key is visible in the browser by design; do not use a secret server key.
4. Before starting the app, set the environment variable:

```powershell
$env:GOOGLE_MAPS_API_KEY = "YOUR_BROWSER_API_KEY"
py app.py
```

macOS/Linux: `GOOGLE_MAPS_API_KEY="YOUR_BROWSER_API_KEY" python3 app.py`.

Without a key, a basic Google Maps iframe is shown if Google permits embedding; the Python controls still work. Interactive markers, flood circles, and route screening require the key and internet access. Google Maps provides its available streets, expressways, water bodies, coastlines and map layers; coverage varies with zoom. This does not modify the public Google Maps app. Google can charge for API requests.

## Demo walkthrough

- Select Bukit Timah, Orchard Road, Bedok, Jurong East, Punggol, Woodlands, Yishun, Changi or HarbourFront. Locations are illustrative area markers, not actual camera coordinates or official flood-prone classifications.
- Select Flooded road, click Start fake live feed. Every 1.5 seconds the browser requests a synthetic RGB frame from Python. Two consecutive high scores produce P1; a single detection produces P2. Stop the stream before changing scenarios for a clean demonstration.
- Verify the pending incident manually. A red 250 m demo zone appears on the interactive map. Request a driving route; Google returns candidates and the Python RouteService rejects segments intersecting verified circles. If all candidates intersect, none is offered. No real-world safety guarantee.
- Select Water receded, process a frame, and verify clearance manually. An empty frame alone never clears a verified flood.
- Use the official historical data section to import an NEA or PUB date. Re-importing updates existing source identifiers. Exports are separate JSON endpoints. Network failures are reported; no fabricated live records are substituted.

## Source structure

```
app.py                         composition root, local HTTP server
models.py                      immutable location/frame/weather/detection models
managers/
  input_output_manager.py      request dispatch, UI state, feed coordination
  ai_manager.py                model interface, detection and persistence
  logic_manager.py             priority, review and history coordination
  data_manager.py              own observations and incident lifecycle
  historical_data_manager.py   official fetch, normalisation, pagination, upserts
camera_feed.py                 animated procedural CCTV renderer
prediction_service.py          fitted logistic regression, optional labelled CSV
incident_matching.py           conservative read-only candidate links
route_service.py               segment-circle screening
ui/index.html                  dashboard, Google Maps, browser event handling
tests/                         pytest cases for all five managers and routing
storage/                       created on first run (two separate SQLite files)
```

## Testing

`python -m pytest -v` runs the suite without external network access or a Google key. Fake camera frames are pixel arrays, not canned detection answers. Nine named Singapore locations × eight conditions; independent streaks, malformed frames, injected model, weather rules, incident transitions, persistence, official fixture pagination and atomic failures, duplicate IDs and route crossings are covered. The model is a deliberately simple synthetic colour/coverage heuristic, not trained AI. A real model can replace `DemoFloodModel.predict(frame)` and a real camera source can replace `FakeCameraFeed.frame(scenario)`; the interface returns coverage and score.

## Data ownership and limits

`internal.sqlite3` contains simulation observations and incidents. `official.sqlite3` contains NEA rainfall (station + timestamp) and PUB alert messages (identifier). Imports use upserts. Internal verified incident counts inform demo risk; official records are stored and exposed separately, not counted as additional incidents or mixed with simulation. V3 provides read-only historical rainfall replay and candidate linking, as well as a logistic model trained on synthetic labelled windows by default. PUB alerts are not treated as unique confirmed floods. No genuine footage, calibrated thresholds, live weather stream, official closures, push notifications or validated real-world predictive model are included. Fake footage and human review are local demo inputs only. The server is localhost-only and not production-hardened. Internal records can be exported through `/api/internal`; external records through `/api/external`. Delete the relevant SQLite file with the server stopped to reset that store.

Official sources: https://data.gov.sg/datasets/d_6580738cdd7db79374ed3152159fbd69/view and https://data.gov.sg/datasets/d_f1404e08587ce555b9ea3f565e2eb9a3/view. Google Routes docs: https://developers.google.com/maps/documentation/javascript/routes/get-alternative-routes .

## V4 competition demo

Use **Play flood progression** for a roughly 22-second sequence: dry, heavy rain, standing water, persistent flood, then recovery. Or choose each stage manually. Camera frames are 640×360 procedural illustrations with moving cars and rain, not photorealistic recordings. The colour heuristic reads actual rendered pixels, and its scores are not calibrated.

A fitted logistic regression outputs a next-30-minute *demo model score* using 30/60 minute rainfall, forecast flag, internal verified incident count and camera coverage. It never authorizes road closure. By default it is fitted on 600 synthetic labelled examples; results are not evidence of predictive accuracy. `FLOOD_TRAINING_CSV` can specify a reviewed external CSV with columns `rain30,rain60,forecast,prior_events,coverage,flood_next30` (0/1 outcome, at least 20 rows and both classes). Prepare time-aligned, independently labelled windows with chronological train/test splits before evaluating real use; lack of a PUB alert is not proof of no flood. No external records are automatically turned into training labels.

Import NEA dates, then select a historical Singapore datetime and click **Run read-only historical replay**. The nearest station within 5 km with all twelve five-minute readings ending at or before the chosen time supplies the 30/60-minute sums. Missing readings are not assumed zero. Replay is read-only and returns rainfall totals and a separate model score; it does not populate the live controls, change active incidents or write internal observations. Forecast, camera coverage and prior verified events are unavailable for this replay and are explicitly zero placeholders. Official raw readings stay in the external database.

`IncidentMatcher` compares verified internal events with PUB alert descriptions using area-name aliases and a 30-minute time window. It returns original IDs as unconfirmed candidate links, does not merge records, and never treats simulated observations as corroboration of a real event. A real deployment needs precise geospatial matching and reviewer-confirmed canonical IDs.

Tests: 106 passed locally, including the randomized and exhaustive camera suites, model scores, risk/closure separation, candidate matching, historical cutoffs and read-only replay. Live Google Maps and government API connectivity were not tested.


### Nine-camera wall and reproducible tests

Click **Randomise all 9 cameras** to assign each location an independently selected scenario. Click **Start islandwide feed** to process moving frames for every camera every two seconds. A camera keeps its assigned condition until a new randomisation; traffic, rain and water ripples vary with its own frame counter. Click any camera tile or interactive Google Maps marker to inspect its detection and review controls. Existing verified incidents still require manual clearance. All positions are illustrative, not a list of actual CCTV sites.

Eight scenarios: dry, rain/wet road, reflection, standing water, flooded road, clear/receded, night rain and severe inundation. The 640×360 scenes include perspective shifts, road markings, foliage, traffic, textured surfaces, irregular water edges and CCTV overlays. They remain stylised procedural imagery, not photorealistic or real footage. The synthetic pixel classifier is not validated for real flood footage.

```powershell
py -m pytest -v
py -m pytest -v --camera-seed=2026
```

The first command randomly assigns a scenario to each camera and prints the seed and assignment. The second reproduces that seed (severe flooding at Woodlands and Yishun, possible flooding at Jurong East and Changi). Both commands also run all 72 location/scenario combinations, so random sampling cannot skip a scenario. The UI accepts the same seed. Camera time is independent per location, and scenario labels are not passed into the detector. Start with a fresh storage directory for a clean demo.

### Temporal separation

HistoricalDataManager fetches, normalises and returns official past observations only. Imports reject future dates and filter future-timestamped records. LogicManager calls FloodPredictor, which alone calculates a 30-minute model score. DataManager records the time of human verification and excludes incident outcomes verified after the prediction cutoff. Legacy incidents lacking a verification timestamp are conservatively excluded from historical counts. The replay uses only readings timestamped at or before the selected historical cutoff; publication delays and retrospectively corrected records are not represented by this API, so this is not a validated as-of backtest. Simulated verified events and official PUB alerts are never merged or double-counted as real flood events. Official alert linking is candidate-only, and official NEA rainfall can feed the separate historical replay. Forecast and camera inputs remain separate from historical retrieval. No genuine live camera feed, validated predictor or production flood routing is claimed.

## V5 naming refactor
Python local variables and manager dependencies use descriptive snake_case (e.g. `historical_data_manager`, `rainfall_60min`, `camera_location`). Browser variables use descriptive camelCase. Standard library names, public JSON field names, and SQLite schemas are retained for compatibility. The standalone `FloodWatch_Preview.html` is a sample snapshot, not a replacement for the running Python server.

## V6 operator-first interface

- Operations is the default tab: incident review queue, camera evidence, weather and demo risk outlook, map, decision controls and active warnings. Choose Approve & publish or Decline warning, enter a reviewer and reason, then confirm the action. An active warning can only be withdrawn through manual clearance.
- Public warnings shows approved incidents and the route checker. Historical data and Administration (including camera scenarios and seeds) are separate tabs. These are UI divisions, not authenticated roles; do not expose this localhost demo to the public internet.
- `IncidentReviewService` validates decisions and `DataManager` persists the transition and decision audit. `WarningService` derives warnings and route zones from the same verified incident records. `CameraSimulationService` coordinates simulated feeds. `app.py` constructs and injects these dependencies; the five main managers remain separate. No duplicated warning table is needed.
- Google Maps supplies real road and water geometry in both the embedded base layer and the keyed interactive map. The client requests high-quality driving polylines, prefers avoiding ferries and filters ferry maneuvers; Python checks the broad Singapore map extent and verified hazard circles. No synthetic roads or straight-line detours are drawn. The broad rectangular map extent is not an exact national boundary or coastline, and actual bridges/tunnels can cross water. If Google cannot return a suitable route, the app displays no suggested route. This does not guarantee a safe or exclusively domestic route.
- The HTML preview is standalone and interactive for sample review decisions, but its sample records reset on reload. It does not call the Python API. Live Google Maps markers and directions require a browser API key and internet; the preview uses an embedded base map or the Google Maps link. Official imports and simulated camera processing require the Python application.
- Validation: 113 pytest cases passed using seed 2026. Real Google Maps API, live government APIs and trained flood-model performance remain unverified. Camera scenes and prediction inputs are synthetic, and all published warnings are demo warnings within this app, not real public alerts.

## V7: public app and restricted operator portal

Run these PowerShell commands from the extracted `FloodWatch_V7` directory:

```powershell
py -m pip install -r requirements.txt
$env:FLOODWATCH_ADMIN_PASSWORD = "choose-your-own-local-password"
$env:FLOODWATCH_ADMIN_USERNAME = "operator"
# Optional: $env:GOOGLE_MAPS_API_KEY = "YOUR_BROWSER_KEY"
py app.py
```

- Public app: http://127.0.0.1:8000/ — published simulated warnings and Google route screening only. The public warning list refreshes while open; in-app alerts appear while the page is open; no background push notifications.
- Staff: http://127.0.0.1:8000/admin — sign in using the configured username and password. No default password. Protected APIs reject unauthenticated requests, and the reviewer name comes from the authenticated session. Sign-out invalidates the session. This is a localhost-only demonstration with a single configured account, in-memory sessions and no production identity provider, HTTPS or rate limiting. Do not expose it to the internet.
- Operations shows the historical evidence panel for the selected camera. Import historical PUB alerts and matching NEA dates via Historical data. The panel uses matching area-name reports (not necessarily unique events or exact road locations), a nearby complete NEA rainfall window, and documented drainage works. Current readings and camera footage remain simulated. No matching record does not establish safety.
- Completed drainage projects are maintained in a separate table of the official store. A curated PUB Upper Bukit Timah Canal reference is included; its exact camera catchment is NOT verified. For additional projects, staff must enter an official PUB link, project dates and scope, and explicitly confirm whether the camera catchment is covered. The program checks the URL domain and dates, not the truth of staff-entered project details. It does not automatically crawl all PUB works or infer that works are absent.
- `HistoricalEvidenceService` derives a qualitative outlook. It distinguishes pre- and post-upgrade reports only after scope confirmation, advises heightened monitoring when rainfall resembles previous events, and never lowers or clears a visible flood on historical grounds. No arbitrary numerical reduction of the logistic model is applied. Archived report timestamps are used as a cutoff; original ingestion availability and historical project-scope verification timestamps are not reconstructed, so the comparison is not a validated backtest. No official raw records are copied into internal storage.
