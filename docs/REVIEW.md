# FloodWatch V7: review and implemented improvements

Review date: 10 December 2026 (Singapore).

## Outcome and scope

Reviewed the supplied local repository's Python application, managers, services, camera generator, prediction, matching and routing logic, SQLite persistence, three interfaces, configuration, dependency file, README and existing tests. The improved working copy retains the original stack, OOP responsibilities, nine-camera simulation, review lifecycle, official-data separation, history/replay, drainage projects, matching and public routing.

Changes were made in a separate writable copy. The Desktop repository and its existing data were not overwritten. This package excludes credentials, databases, runtime caches and Git metadata. Nothing was pushed or deployed.

**This is an improved local prototype, not a production-readiness certification.** Full browser and live-provider verification could not be completed in the restricted execution environment.

## Prioritised findings

| Priority | Finding | Result |
| --- | --- | --- |
| Critical | No critical exploit was demonstrated in the reviewed local-only configuration. | No claim of a complete penetration test or deployment certification. |
| High | Single-camera scenarios did not update islandwide assignments; the next frame could revert a selected recovery scenario. | Fixed: successful simulation saves the assignment. Regression verifies recovery survives the next frame. |
| High | Public route controls could stay disabled after a feed outage, or be re-enabled by a completing request while the feed was still unavailable. | Fixed: shared planner tracks map readiness, feed health and pending work separately. |
| High | An initial public-page fetch failure prevented its refresh timer from starting. | Fixed: bootstrap retries independently; manual refresh added. |
| High | Routes could be displayed for old endpoints or a warning set different from that used by the server. | Fixed: endpoint edits invalidate requests; server returns warning IDs; mismatches discard results. |
| High | Incident identity protection did not detect a newer frame for the same incident. | Fixed for the UI: decisions carry the reviewed frame timestamp; mismatches are rejected. Legacy direct callers may omit the optional timestamp. |
| High | The single-threaded server could be monopolised by an incomplete request body. | Changed to threaded request handling, ten-second socket timeout, and explicit application locking. Socket-level behaviour still requires an unrestricted runtime test. |
| High | Malformed imported alert structures could later break historical rendering; nonfinite model features could contaminate training. | Fixed: validate imported alert details, rainfall, station coordinates and model features before storage/training. |
| Medium | Forecast strings such as `"false"` became true; decision reason limits were client-only; route collections lacked structural/work limits. | Fixed: explicit boolean validation, 500-character server limit, 10-route/20,000-point limits. |
| Medium | Nonstandard JSON numbers and extreme exponents were accepted; request and server errors were inconsistently handled. | Fixed: finite JSON numbers, one content length, fixed size limit, JSON error handling and generic unexpected-error responses. |
| Medium | No failed-login limit; sessions could grow without a cap; no loopback Host check. | Added local five-failure/minute throttle, 100-session cap, expiry cleanup and Host validation. |
| Medium | Rainfall windows scanned all stored NEA records; public warnings loaded all incident history. | Added a source/timestamp expression index and SQL window filter, incident index and verified-only warning query. No large-data load benchmark was performed. |
| Medium | Operator and public route implementations were duplicated; large inline scripts/styles made maintenance difficult. | Extracted page assets; shared request, map-loader and route-planner code. No new runtime library. |
| Medium | Feed and progression could both run depending on the order controls were used. | Starting either stops the other; manual single-camera changes stop progression. |
| Medium | Same-day drainage publication was submitted at 23:59:59 and rejected as future until the day ended. | UI uses start of the Singapore day, with the date-precision assumption documented. |
| Medium | Background refresh repeatedly rebuilt unchanged elements and map overlays. | Unchanged state skips rendering; map overlays update only when their relevant state changes. |
| Medium | Errors lacked a consistent visible location, important controls had weak keyboard feedback, and historical evidence crowded the decision area. | Added connection/retry status, focus styles, tab keyboard navigation, busy feedback and collapsible history. |
| Low | The README linked to a technical guide not included in the repository; test dependencies were bundled with runtime dependencies. | Added the guide, rewrote setup instructions and separated development requirements. |
| Low | Stale “new warning” text remained after warnings were withdrawn; sign-in could be submitted repeatedly while pending. | Alert text updates on withdrawals; sign-in shows progress and disables duplicate submission. |

## UI/UX changes

Preserved the dark teal FloodWatch identity and existing workflows. Refined shared typography, spacing, focus and hover states, compact-screen rules and reduced-motion support. Operator evidence keeps the camera, measurements and decision controls prominent; detailed historical context is expandable. The public page explains unavailable routing and exposes connection status and retry controls. Navigation now has tab semantics and Left/Right/Home/End keyboard handling. All dynamic report and decision text continues to use text nodes rather than HTML injection.

These CSS/markup changes were structurally checked but **not visually signed off** at desktop/tablet/mobile sizes. A browser could not be launched successfully in this environment.

## Validation performed

| Check | Result | Evidence / qualification |
| --- | --- | --- |
| Existing tests | 118 assertion cases passed before and after changes | Existing functions and parameter combinations executed with seed 2026 through a temporary compatibility adapter because pytest was unavailable. This was not a native pytest run. |
| New Python regressions | 19 passed, 1 skipped | `unittest`, using `FLOODWATCH_TEST_TRANSPORT=memory`. Real HTTP request bytes processed by the application's actual parser/handlers; no network socket used. |
| New frontend logic checks | 12 passed | Node test runner with controlled DOM/map/API doubles. Covers request races, outage recovery, endpoint edits, ferry exclusion, warning revisions, public startup retry and authentication errors. |
| Markup/assets | Passed for all three pages | Balanced markup, unique IDs, existing label targets, script element references and local assets. |
| Python compilation and JavaScript parsing | Passed | Syntax checks; not substitutes for browser execution. |
| Live localhost HTTP | Blocked | Windows returned socket permission error 10013. The original attempt had 14 connection errors; these were not application assertion failures and are not counted as passes. |
| Slow-client socket behaviour | Not verified | Explicitly skipped in memory mode. Test is included for unrestricted execution. |
| Browser rendering and complete click-through | Blocked | Headless Edge failed to launch; connected browser reported unavailable. No visual screenshots or browser-pass claims. |
| Live Google Maps and route responses | Not verified | No configured user API key; route state logic tested with doubles. |
| Live NEA/PUB imports | Not verified | Fetch/normalisation, pagination, atomic rollback and replay tested with fixtures; no live external fetch claimed. |

Covered business flows include all 72 camera/scenario combinations, per-camera persistence, randomized islandwide frames, pending/verified/dismissed/cleared transitions, audit identity, duplicate/concurrent approvals, stale incident/frame rejection, persistence across restart, route segment intersection, official/internal isolation, upserts/pagination, historical time cutoffs, complete rainfall windows and read-only replay.

## Remaining limitations and recommendations

1. **Complete the real-browser smoke test before relying on the updated package.** Run the normal pytest suite and HTTP regressions on the local machine, then test login, every tab, feed/progression, approval/decline/clearance and public refresh at desktop, tablet and mobile widths. Exercise keyboard navigation, a temporary server outage and recovery.
2. **Test providers with actual configuration.** Enable restricted Google Maps/Routes browser access and verify a crossing route is rejected while an acceptable alternative can be drawn. Import real available NEA/PUB dates, including a rainfall window across midnight. API schema and availability remain external dependencies.
3. **Keep this as a local demonstration.** Generated CCTV and synthetic training do not establish flood detection accuracy, forecast calibration or safe roads. Real deployment needs labelled evaluation, operational monitoring, proper identity/TLS infrastructure and an appropriate hosting server.
4. **Long imports still serialise application access.** Imports have bounded waiting and atomic persistence, but can delay state reads while holding the shared lock. Add background jobs if concurrent usage becomes a requirement.
5. **History is unbounded.** No user data was deleted or retention rule invented. Long-running feeds grow observations, and full historical exports can become large. Add agreed retention/export pagination before sustained operation.
6. **Historical matching remains approximate.** Area-name matching and imported alert counts are not a complete archive or unique flood-event count. Drainage scope and source truth require human review. Date-only project input cannot resolve intra-day publication timing.
7. **Routing remains candidate screening.** The map extent is not a national boundary or road-network proof. A 250 m circle is a demo assumption; Google may return no usable alternative. Feed/map uncertainty invalidates candidates but cannot guarantee physical safety.

## Reproduce checks

From the project folder after installing `requirements-dev.txt`:

```powershell
py -m pytest -q --camera-seed=2026
py -m unittest discover -s tests -p test_regressions.py -v
py -m unittest discover -s tests -p test_ui_markup.py -v
node --test tests/ui_logic.test.cjs
```

For restricted environments only, set `$env:FLOODWATCH_TEST_TRANSPORT = "memory"` before the regression command. Remove it to restore real-socket tests. The normal pytest command does not require this environment variable on an unrestricted machine.

## Reference checks

The official [Google Routes JavaScript reference](https://developers.google.com/maps/documentation/javascript/reference/route), [NEA rainfall dataset](https://data.gov.sg/datasets/d_6580738cdd7db79374ed3152159fbd69/view) and [PUB flood-alert dataset](https://data.gov.sg/datasets/d_f1404e08587ce555b9ea3f565e2eb9a3/view) were consulted for the integrations. The bundled [Upper Bukit Timah Canal source](https://www.pub.gov.sg/Resources/News-Room/PressReleases/2026/10/PUB-completes-upgrading-of-Upper-Bukit-Timah-Canal-to-strengthen-flood-resilience) resolves to an official PUB page. Source access is not equivalent to exercising the live integrations from this application.
