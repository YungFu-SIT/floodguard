# FloodWatch SG

**Monitor simulated flooding. Review the evidence. Publish a warning.**

Nine synthetic camera feeds, operator approval, public warnings, historical imports and optional Google Maps route checks. This is a local demonstration, not emergency guidance.

## Start in three steps

**1. Open this folder** in VS Code. Open **Terminal → New Terminal** in the folder containing `app.py`.

**2. Install and run** with Python 3.10 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:FLOODWATCH_ADMIN_PASSWORD = "choose-your-own-local-password"
.\.venv\Scripts\python.exe app.py
```

**3. Open the application:**

| Page | Address |
| --- | --- |
| Operator dashboard | http://127.0.0.1:8000/admin |
| Public warnings | http://127.0.0.1:8000/ |

Sign in as **operator** with your chosen password. Keep the terminal open. Press **Ctrl+C** to stop. On a later run, use the last two commands. A new terminal needs the password set again; there is no default password.

<details>
<summary>macOS / Linux commands</summary>

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export FLOODWATCH_ADMIN_PASSWORD="choose-your-own-local-password"
.venv/bin/python app.py
```

</details>

## Try the full workflow

1. In **Operations**, select a pending incident and inspect the camera frame, rainfall and risk score. Expand **Historical context & drainage works** for supporting context.
2. Enter a reason and choose **Approve & publish** or **Decline warning**. Only approval publishes a warning.
3. Open the public page. It refreshes every five seconds while visible. Connection errors appear explicitly; **Refresh** retries immediately.
4. To demonstrate recovery, pause the feed/progression in **System settings**. Choose the same camera, select **Water receded**, and process the scenario.
5. Return to **Operations**, select the active warning and **Confirm clearance** with a reason. The warning and its route exclusion zone are withdrawn.

Single-camera scenario changes remain assigned on the next islandwide frame. Randomising assigns a new set but does not withdraw verified warnings. An ongoing detection can create a new incident after a previous one was declined. Seed **2026** reproduces startup scenarios; leave it blank for random assignments. Feed and progression cannot run together.

## Historical data

Choose NEA rainfall or PUB flood alerts and a date, then **Import records**. Imports require internet access and update matching IDs without duplication. Failed imports do not partially save new records.

Replay requires a complete nearby 60-minute rainfall window; missing readings are not zero. Import both dates if the window crosses midnight. Replay never changes warnings or camera observations.

Drainage projects need a PUB HTTPS source, completed/published dates and an explicit catchment applicability choice. Date-only entries use midnight Singapore time; use exact timestamps through the Python manager API when publication-time precision matters.

## Optional Google Maps

Monitoring and approval work without a key. An embedded base map may load with internet access; warning overlays and route checks require a key.

1. In Google Cloud, enable **Maps JavaScript API**, **Routes API** and billing.
2. Create a **browser key** restricted to those APIs and `http://127.0.0.1:8000/*`. Set billing alerts and quotas.
3. Stop the app, set the key and restart:

```powershell
$env:GOOGLE_MAPS_API_KEY = "YOUR_BROWSER_KEY"
.\.venv\Scripts\python.exe app.py
```

The key is intentionally browser-visible; do not use an unrestricted server secret. Google routes are screened against 250 m published demo zones. A suitable alternative may not exist, and a screened route is not guaranteed safe.

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q --camera-seed=2026
```

The added regression tests also run without pytest:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_regressions.py -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_ui_markup.py -v
```

With Node.js 18+, run `node --test tests/ui_logic.test.cjs`. Node is only needed for frontend tests. These checks do not replace browser/device testing. See [the review report](docs/REVIEW.md) for verified results and limitations.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `py` not recognised | Install Python and reopen the terminal, or use your working `python3`/`python` command. |
| Missing Pillow | Install requirements with the same interpreter that runs the app. |
| Sign-in disabled | Set `FLOODWATCH_ADMIN_PASSWORD` before starting. |
| Too many failed sign-ins | Wait one minute; five failed attempts trigger the local limit. |
| Evidence changed during review | Refresh and inspect the latest frame; pause the demo feed if needed. |
| Port 8000 occupied | Set `$env:PORT = "8001"` and use that port in URLs/key restrictions. |
| Map unavailable | Check connection, key restrictions, enabled APIs and billing; reload after fixing configuration. |
| Warnings remain after restart | Expected: records persist in `storage/`. Clear them in Operations. For a fresh demo, stop the app, back up and rename `storage/`. |
| Import slow | Imports are bounded and atomic, but other state requests can wait while an import holds the local application lock. |

[Architecture and limitations](docs/TECHNICAL_GUIDE.md) · [Review findings and test results](docs/REVIEW.md)



## Live demo

**App:** https://floodguard-3-bojx.onrender.com
**Staff portal:** https://floodguard-3-bojx.onrender.com/admin (username `operator`, password `demo123`)

1. In the staff portal, open an **Urgent** incident, type a reason and click **Approve & publish**.
2. Open the app link: the warning appears on the map, and **Plan your journey** routes around it.

> Free hosting: the first load may take up to a minute. Data is simulated and resets on restart.
