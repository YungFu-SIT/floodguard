# FloodWatch SG · V7

**Singapore flash flood monitoring and response — hackathon prototype**

Monitor nine simulated cameras, review suspected floods, publish warnings and check alternative driving routes.

[Quick start](#quick-start) · [Demo walkthrough](#demo-walkthrough) · [Google Maps](#optional-google-maps) · [Tests](#run-tests) · [Troubleshooting](#troubleshooting)

> **Demo only:** Camera footage, current weather, predictions and published warnings are simulated. Do not use this app for emergency decisions or expose the local server to the internet.

## Quick start

### 1. Prepare the project

- Install [Python 3.10 or newer](https://www.python.org/downloads/) and [VS Code](https://code.visualstudio.com/).
- Extract the ZIP and open the **FloodWatch_V7** folder in VS Code.
- Select **Terminal → New Terminal**. Make sure the terminal is in the folder containing `app.py` and `requirements.txt`.

### 2. Install and start (Windows PowerShell)

Copy the commands below into the terminal. Replace the example password with your own local demo password.

```powershell
py -m pip install -r requirements.txt
$env:FLOODWATCH_ADMIN_PASSWORD = "choose-your-own-local-password"
py app.py
```

The terminal will display the public and admin URLs. Leave it running while using the application.

### 3. Open FloodWatch

| Page | Address |
| --- | --- |
| Staff / operator dashboard | [http://127.0.0.1:8000/admin](http://127.0.0.1:8000/admin) |
| Public flood warnings | [http://127.0.0.1:8000/](http://127.0.0.1:8000/) |

Sign in to the staff dashboard with:

- **Username:** `operator` (default)
- **Password:** the password you set in Step 2. There is no default password.

**Stop:** press `Ctrl+C` in the terminal. To restart, run `py app.py` again. If you open a new terminal, set the password again first.

<details>
<summary><strong>Using macOS or Linux?</strong></summary>

Run from the extracted project folder:

```bash
python3 -m pip install -r requirements.txt
export FLOODWATCH_ADMIN_PASSWORD="choose-your-own-local-password"
python3 app.py
```

The same URLs and login details apply. If pip requires a virtual environment, see [Troubleshooting](#troubleshooting).

</details>

## Demo walkthrough

The app starts with nine cameras and reproducible scenario seed `2026`.

| Step | What to do |
| --- | --- |
| 1 | Open **Operations** and select an urgent incident (e.g. Woodlands). Review the camera footage, rainfall and risk outlook. |
| 2 | Enter a reason and select **Approve & publish**, or **Decline warning**. Only approval publishes a warning. |
| 3 | Open the public app in another tab to see the published warning and in-app alerts. With Google Maps configured, try a route avoiding the warning zone. |
| 4 | To simulate recovery, open **System settings**, stop any running feed/progression, select the same camera and **Water receded**, then click **Process selected scenario**. |
| 5 | Return to **Operations**, select the active warning, enter a reason and choose **Confirm clearance**. The warning is withdrawn. |

To vary the demonstration, use **System settings → Nine-camera simulation**. Enter `2026` for the same scenarios or leave the seed blank for a random assignment. Click **Randomise cameras**, then **Start simulated feed** or **Process next islandwide frame**. Randomising does not clear existing verified warnings. A declined incident may reappear if subsequent frames still show flooding.

## Where to find things

| Staff tab | Purpose |
| --- | --- |
| Operations | Review camera evidence, approve/decline warnings and confirm clearance. |
| Public warnings | View warnings that have been approved. |
| Historical data | Import NEA rainfall and PUB flood alerts; replay past rainfall; inspect records and drainage works. |
| System settings | Configure the simulated cameras and run flood scenarios. |

For official data, choose **Historical data → Official records**, select **NEA** or **PUB**, select a past date and click **Import records**. Internet access is required. Repeated imports update existing records. Read-only replay requires a complete nearby rainfall window. See the [technical guide](docs/TECHNICAL_GUIDE.md#historical-data) for details.

## Optional: Google Maps

You can run the monitoring and approval workflow without a key. For interactive map markers, flood zones and alternative routes:

1. Open [Google Cloud Console](https://console.cloud.google.com/), create/select a project and enable billing.
2. Enable **Maps JavaScript API** and **Routes API**.
3. Create a browser API key, restrict it to those APIs and the website `http://127.0.0.1:8000/*`. Set quotas and billing alerts.
4. Stop the server (`Ctrl+C`). In the same PowerShell terminal, run:

```powershell
$env:GOOGLE_MAPS_API_KEY = "YOUR_BROWSER_API_KEY"
py app.py
```

On macOS/Linux, use `export GOOGLE_MAPS_API_KEY="YOUR_BROWSER_API_KEY"` and `python3 app.py`.

Google Maps requires internet access and may incur charges. Without a key, a basic embedded map may be available; full route screening and warning overlays are unavailable. Do not use a secret server key in the browser. Routes are screened against simulated warning zones, not guaranteed safe.

## Run tests

In a second terminal in the project folder, run either command:

```powershell
py -m pytest -q --camera-seed=2026
```

```powershell
py -m pytest -v
```

The first reproduces the demo; the second assigns random camera scenarios and prints the seed. Both also test all 72 camera/scenario combinations and the managers/services. No Google Maps key or live government APIs are required. On macOS/Linux, replace `py` with `python3`.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `app.py` or `requirements.txt` not found | Open the extracted **FloodWatch_V7** folder, not the ZIP or its parent. |
| `py` not recognised | Install Python, reopen VS Code, or use `python` if that is your Python 3 command. |
| `No module named PIL` or `pytest` | Run the dependency installation using the same Python command used to launch the app. |
| Admin sign-in disabled / invalid credentials | Stop the server, set `FLOODWATCH_ADMIN_PASSWORD`, restart and use username `operator` unless customised. |
| Port 8000 already in use | Stop the previous app or set `$env:PORT = "8001"` before launching. Use port 8001 in the URLs and key restrictions. On macOS/Linux use `export PORT=8001`. |
| Map missing | Check internet access, billing, enabled APIs, key and website restrictions. |
| Import or replay fails | Try an available historical date; a complete rainfall window is required for replay. Missing data is not assumed to be zero. |
| Old warnings remain | Records persist. Clear them through Operations, or stop the server, back up and rename `storage/` for a fresh demo. The app recreates it on startup. |

<details>
<summary><strong>Optional: isolated Python environment (if pip installation fails)</strong></summary>

Windows PowerShell (no activation required):

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:FLOODWATCH_ADMIN_PASSWORD = "choose-your-own-local-password"
.\.venv\Scripts\python.exe app.py
```

For tests, use `.\.venv\Scripts\python.exe -m pytest -q`.

macOS/Linux:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export FLOODWATCH_ADMIN_PASSWORD="choose-your-own-local-password"
.venv/bin/python app.py
```

For tests, use `.venv/bin/python -m pytest -q`.

</details>

---

**For developers:** [Technical guide — architecture, storage, historical data, configuration and limitations](docs/TECHNICAL_GUIDE.md).
