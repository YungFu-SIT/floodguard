# FloodWatch technical guide

## Responsibilities

| Component | Responsibility |
| --- | --- |
| `app.py` | Application construction, loopback HTTP server, session enforcement, allowlisted assets. |
| `InputOutputManager` | Dispatch and view state; shared HTTP application lock. |
| `AIManager` | Synthetic visual detection and per-location persistence streaks. |
| `LogicManager` | Priority, incident creation, prediction and historical context. |
| `DataManager` | Internal SQLite observations, incidents and transactional decision audit. |
| `HistoricalDataManager` | Separate official data, atomic paginated imports, drainage works and rainfall windows. |
| `CameraSimulationService` | Scenario assignments, generated frames and assessments. |
| `IncidentReviewService` / `WarningService` | Validated review decisions; public warnings derived from verified incidents. |
| `RouteService` | Route segment intersection with 250 m published demo circles. |
| `FloodPredictor` | Synthetic logistic model by default; optional labelled CSV. |
| `IncidentMatcher` / `HistoricalEvidenceService` | Read-only approximate report matching and historical context. |
| `ui/common.js` / `ui/routes.js` | Shared requests, map loading and route state. |
| Other `ui/*.js` | Page-specific rendering and interactions. |

No frontend build step or new runtime package. Python and Pillow run the application. pytest and optional Node run tests.

## Incident lifecycle

`pending → verified → cleared`, or `pending → dismissed`.

Detection opens a pending incident. Neither rainfall nor predicted risk publishes a warning. Verified incidents require explicit operator clearance. Reasons and authenticated identity are saved transactionally. Repeated/stale incident IDs are rejected. The UI supplies the frame timestamp so an intervening frame update invalidates the decision.

Two strong detections produce persistent detection. Scenario changes remain assigned for future frames. Randomisation resets streaks; dismissal/clearance resets the location's streak. Existing warnings are not cleared automatically.

## HTTP and concurrency

The server binds to `127.0.0.1`, with separate request threads. Shared SQLite connections and state operations are serialised by `InputOutputManager.lock`. The connections use `check_same_thread=False` only with this HTTP lock. Any in-process multithreaded consumer must acquire that lock too.

Request bodies are read before acquiring the application lock; socket reads time out after ten seconds. POSTs require JSON, a single content length, at most 2 MB, finite numbers, valid origin if present, and a loopback Host. Unexpected errors return generic JSON; details go to server logs. Static files use a fixed allowlist.

Official imports still hold the application lock. An elapsed 45-second budget between pages plus per-fetch 15-second timeout bounds normal network waiting to roughly one minute. Imports are not asynchronous; a background import worker remains a possible improvement for concurrent use.

## Authentication

`FLOODWATCH_ADMIN_PASSWORD` is required; username defaults to `operator`. Sessions expire after one hour, use HttpOnly/SameSite=Strict cookies and are lost on restart. Five failed attempts lock the local sign-in for one minute; sessions are capped at 100.

This does not provide production accounts, password storage, TLS, shared sessions or internet-facing deployment security. Cookies are not Secure because the supported local server uses HTTP.

## Storage and historical data

`storage/internal.sqlite3` stores internal observations, decisions and incidents. `storage/official.sqlite3` stores official records and drainage projects. Existing data/schema are retained; indexes accelerate incident and rainfall queries. The rainfall expression index requires SQLite JSON support, included in current Python distributions.

- [NEA rainfall API](https://data.gov.sg/datasets/d_6580738cdd7db79374ed3152159fbd69/view)
- [PUB flood alerts API](https://data.gov.sg/datasets/d_f1404e08587ce555b9ea3f565e2eb9a3/view)

Import pages are validated before a single commit. IDs upsert existing records. Repeated pagination tokens, future dates, invalid rainfall/coordinates and malformed alerts are rejected. Dates use Singapore time; stored timestamps are normalised to UTC.

Rainfall replay requires twelve five-minute readings from one station within five kilometres, ending at the requested time rounded down to five minutes. No future observations are used. Unavailable forecast/camera/history features use explicitly labelled zero placeholders. Replay leaves live state unchanged.

Drainage source URLs are validated for format/host, not factual truth. Operators must read the source. Date-only UI entries use midnight Singapore time; exact times can be passed through the manager. The bundled Upper Bukit Timah project is regional context, not confirmation of protection at the demo camera.

## Routes

The shared planner uses Google's [Routes JavaScript library](https://developers.google.com/maps/documentation/javascript/reference/route), requesting driving alternatives and avoiding ferries. Candidates without usable paths/steps, or with ferry manoeuvres, are excluded. The server checks map bounds and every segment, returning the warning IDs used.

Endpoint edits, warning changes, feed outages and map failures invalidate outstanding results. Different returned warning IDs also invalidate the candidate. Route controls recover after a feed outage. There is no custom road-network router and no guarantee Google returns an acceptable alternative.

## Configuration

| Variable | Default / meaning |
| --- | --- |
| `FLOODWATCH_ADMIN_PASSWORD` | Empty disables sign-in. |
| `FLOODWATCH_ADMIN_USERNAME` | `operator` |
| `GOOGLE_MAPS_API_KEY` | Empty disables interactive overlays/routes. Browser-visible key. |
| `PORT` | `8000` |
| `FLOOD_TRAINING_CSV` | Optional `rain30,rain60,forecast,prior_events,coverage,flood_next30` CSV. |

Training requires at least 20 rows and both 0/1 labels. Features must be finite; rainfall 0–500 with rain60 ≥ rain30, forecast 0/1, integral nonnegative event counts and coverage in [0,1]. Valid input shape does not establish accuracy or calibration.

## Restricted-environment testing

Normal regression tests use a real localhost server. Set `FLOODWATCH_TEST_TRANSPORT=memory` only when sockets are unavailable. This sends HTTP bytes through the real parser/handlers in memory and skips the slow-client socket test. It does not replace live HTTP/browser verification. See [REVIEW.md](REVIEW.md) for the recorded results.
