# Cloud-Based Telecom Customer Churn Analysis

## Deliverables and verification scope

Open `START_HERE.txt` first. The `submission/` directory contains the editable
ABCD report, PDF, captioned local walkthrough video, screenshots, offline dashboard
and Postman collection. `Telco_Assignment_ABCD.zip` is the portable share archive.

The pipeline, three automatic 120-second runs, four successful API reads and one
HTTP 404 test were verified locally. Eight integrity checks pass; see
`outputs/validation_results.json`. Cloud deployment was omitted at the user's
request and is not demonstrated. ABCD identities and member contributions remain
intentional placeholders for the group to finalize. The original cloud rubric
requirement is therefore not fulfilled by this local package.

The video is a 140-second captioned walkthrough of real local evidence, without
audio. It is not a live cloud recording. Use `group_details.json` to maintain
the report's identity/contribution fields. To regenerate document/video materials,
install `requirements-report.txt` into the same virtual environment, then run
`build_materials.py --report` and `build_video.py`.

The optional screenshot helper requires Playwright for Node and an existing Chrome
installation (`CHROME_EXECUTABLE` can override the executable). The generated
screenshots and complete request/response JSON are already included, so those
tools are not needed to read the report or rerun the core pipeline.

All project-owned packages, data, outputs, caches and local Prefect files live
in this directory: `.venv/`, `data/`, `outputs/`, `.cache/` and `.prefect/`.
The virtual environment uses the existing Python runtime; recreate it from
`requirements.txt` when moving to another computer instead of copying `.venv`.
Use `bash run.sh` commands below to preserve the project-local runtime paths.

Business question: which customer characteristics and services are associated
with customer churn? This is an educational analysis, not a causal study.

## 1. Environment (Python 3.10+)

Use an installed Python 3.10 or newer (3.12 recommended). From the project directory:

```sh
bash setup.sh
source .venv/bin/activate
```

On another computer with Python 3.10+, use `python3 -m venv .venv`.
Keep a record of the installed versions with `python -m pip freeze > installed-versions.txt`.

## 2. Run locally first

```sh
bash run.sh local
```

The first run downloads the IBM CSV; subsequent runs reuse the preserved original.
Open `outputs/` and inspect the seven PNGs and `run_summary.json`.
Review types, missing values, summary statistics, normalization, correlation and
feature importance CSVs. There should be 7,043 source rows and 11 missing numeric
cells before imputation. Verify actual output instead of assuming results.

Normalization in `normalized.csv` is an EDA deliverable. The model independently
fits its preprocessing on training data only. Held-out permutation importance
measures predictive association, not causation. SeniorCitizen is a binary indicator
and is treated as categorical. Train/test splitting is deterministic and stratified.

## 3. Connect Prefect Cloud

Create/sign in to your Prefect Cloud account and create/select a workspace:
https://app.prefect.cloud

```sh
bash run.sh login
bash run.sh once
```

Check the Cloud dashboard for a completed flow, four task runs, logs and the
`telco-run-summary` artifact. The PNGs remain in the execution machine's outputs
directory; the cloud artifact displays numeric summary metrics.

## 4. Enable the schedule

```sh
bash run.sh serve
```

Leave this terminal/process running. It registers `telco-every-two-minutes` with
a 120-second interval and one concurrent run. Wait for at least three completed
scheduled runs (roughly 6-8 minutes). Check their start times and durations.
On shutdown, serve normally pauses its schedule. Do not claim unattended cloud
execution if the process runs on a laptop. For fully cloud-hosted execution,
copy this project to an existing cloud VM with Python 3.10+, install its dependencies,
authenticate to the same workspace, and run this serve command there instead.
Keep the VM process running for the assessment period required by your course.
No inbound VM ports are needed for this process to contact Prefect Cloud.

## 5. API evidence (second terminal)

Activate the same virtual environment. In the Prefect workspace settings obtain
the workspace API URL and an API key. Set them in this terminal without putting
the key into code, screenshots or source control:

```sh
export PREFECT_API_URL='https://api.prefect.cloud/api/accounts/YOUR_ACCOUNT_ID/workspaces/YOUR_WORKSPACE_ID'
read -s 'PREFECT_API_KEY?Paste API key (hidden): '
export PREFECT_API_KEY
```

The hidden-input syntax above is for macOS zsh. On bash, use
`read -s -p 'Paste API key: ' PREFECT_API_KEY` instead, then export the variable.
Get the deployment UUID from its Cloud details page or URL. Use the UUID, not its name:

```sh
bash run.sh api YOUR_DEPLOYMENT_UUID
```

This demonstrates real deployment/schedule, flow, completed run and log responses.
Each request's method, URL, body, actual HTTP status and JSON response is saved in
`outputs/api/`. The API key is not written into these evidence files.
This Python HTTP client satisfies the assignment's "API client or equivalent tool".
For Postman, replicate the exact saved URLs/methods/bodies with Bearer authentication.
Capture request and response/status screenshots without revealing the token.
If a request fails, resolve it and rerun; do not fabricate successful responses.

## 6. Screenshots and report

Capture the dataset preview, data types/statistics, missing counts before/after,
normalization/encoding explanation, seven charts, Cloud task graph/logs, active
120-second schedule, at least three completed scheduled runs, Cloud summary
artifact, and four successful API request/response/status examples.

Report sections: group/member details, business problem, dataset/source, architecture,
preprocessing, EDA findings, feature importance/model limitations, DataOps and cloud
execution, API evidence, conclusions, and each member's contribution. Use actual
results; write findings only after inspecting outputs.

Submit `<groupid>.docx` or `<groupid>.pdf` once for the group. Record a video showing
the problem, data, charts, cloud schedule/logs and API evidence, and upload it to
the course's shared Google Drive. Check the portal for the exact due date.

## Scope and practical limits

The full preprocessing/EDA/model workflow repeats every two minutes. Original data
is downloaded once, so this is periodic batch reprocessing, not a live data feed.
Outputs overwrite previous files; Prefect preserves run history. Measure runtime
on the execution host and keep it under 120 seconds to avoid building a backlog.
Do not run two schedulers writing into this same project directory concurrently.
Cloud VM and Prefect plan usage may incur charges; use existing course resources
and check the account's actual limits. No paid infrastructure has been provisioned.

Dataset: https://github.com/IBM/telco-customer-churn-on-icp4d/blob/master/data/Telco-Customer-Churn.csv
Prefect deployment guide: https://www.prefect.io/docs/v3/how-to-guides/deployments/create-deployments
Prefect API guide: https://www.prefect.io/docs/v3/api-ref/rest-api
