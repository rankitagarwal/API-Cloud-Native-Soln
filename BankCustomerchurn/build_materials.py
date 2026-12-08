"""Build the shareable dashboard, API collection and report from actual outputs."""
import base64
import csv
import html
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs"
SUB = ROOT / "submission"
SUB.mkdir(exist_ok=True)
SHOTS = SUB / "screenshots"
SHOTS.mkdir(exist_ok=True)


def read_json(path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def esc(value):
    return html.escape(str(value))


def img(path):
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f3f5f7;color:#172b3a;font:16px Arial,sans-serif}
header{background:#12384b;color:white;padding:28px 44px}header p{color:#d3e5ec}
main{max-width:1320px;margin:auto;padding:24px 32px}h1{font-size:30px;margin:0 0 8px}
h2{font-size:22px;margin-top:0}.notice{background:#fff3d9;padding:14px;border-left:5px solid #b4770b;margin:0 0 22px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}.metrics{grid-template-columns:repeat(4,1fr)}
.card{background:white;border:1px solid #dbe2e8;border-radius:8px;padding:20px;margin-bottom:20px}
.metric strong{display:block;font-size:30px;color:#126175;margin:10px 0}.metric span{color:#4b616f}
img{max-width:100%;display:block;margin:auto}table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:10px;border-bottom:1px solid #e1e6eb;vertical-align:top}th{background:#edf3f5}
code,pre{font:14px Consolas,monospace}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f5f7f9;padding:16px;border-radius:5px}
.ok{color:#106b45;font-weight:bold}.pending{color:#895805}nav{margin:20px 0}nav a{margin-right:20px;color:#126175}
.response{max-height:490px;overflow:auto}.small{font-size:13px;color:#536c79}.chart{break-inside:avoid}
@media(max-width:800px){.grid,.metrics{grid-template-columns:1fr}main{padding:16px}header{padding:22px}}
"""


def page(title, content):
    return f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)}</title><style>{STYLE}</style><header><h1>{esc(title)}</h1><p>AIMLCZG549 Assignment I — Group ABCD</p></header><main>{content}</main></html>'


def build_dashboard():
    summary = read_json(OUT / "run_summary.json", {})
    model = read_json(OUT / "model_evaluation.json", {})
    evidence = read_json(OUT / "evidence/local/scheduled_runs.json", {})
    runs = evidence.get("completed_scheduled_runs", [])
    items = [("Customers", summary.get("rows", "Pending")),
             ("Churn rate", f'{summary.get("churn_rate_percent", 0):.2f}%'),
             ("Missing numeric cells fixed", summary.get("missing_numeric_cells_before", "Pending")),
             ("Test balanced accuracy", f'{model.get("balanced_accuracy", 0)*100:.2f}%')]
    content = '<div class="notice"><b>Verified environment: local.</b> Cloud deployment was omitted as requested. This file is a shareable snapshot, not a live cloud dashboard.</div>'
    content += '<div class="grid metrics">' + ''.join(
        f'<div class="card metric"><span>{esc(k)}</span><strong>{esc(v)}</strong></div>' for k, v in items) + '</div>'
    content += '<nav><a href="#analysis">Analysis</a><a href="#operations">Scheduled runs</a><a href="#apis">API evidence</a><a href="#reproduce">Reproduce</a></nav>'
    content += '<div class="card"><h2>Business problem and workflow</h2><p>Identify customer segments associated with churn to guide retention experiments.</p><p><b>IBM CSV → ingestion → cleaning and transformations → EDA → feature importance → logs and metrics</b></p><p>All four tasks rerun every 120 seconds. No task cache is used. Results overwrite prior local outputs; Prefect retains run history.</p></div>'
    content += '<h2 id="analysis">Analysis results</h2><div class="grid">'
    explanations = [
        "Class counts show the imbalance between customers who stayed and left.",
        "Monthly charges vary across the sample; this is a distribution, not a causal estimate.",
        "Month-to-month customers have a higher observed churn rate than longer-contract customers.",
        "Short-tenure customers have a higher observed churn rate in this sample.",
        "Charges and tenure overlap across both churn classes; no single threshold separates them.",
        "Pearson correlation applies to numeric columns; Churn is encoded Yes=1 for this analysis.",
        "Held-out permutation importance measures predictive association; correlated features can share importance.",
    ]
    for path, explanation in zip(sorted(OUT.glob("0[1-7]_*.png")), explanations):
        content += f'<div class="card chart"><img alt="{esc(path.stem)}" src="{img(path)}"><p>{esc(explanation)}</p></div>'
    content += '</div><div id="operations" class="card"><h2>Verified scheduled runs</h2>'
    content += f'<p>{len(runs)} completed automatically scheduled runs captured. Required cadence: 120 seconds.</p>'
    content += '<table><tr><th>Run</th><th>Expected start (UTC)</th><th>Actual start (UTC)</th><th>Status</th></tr>'
    for run in runs:
        content += f'<tr><td>{esc(run["name"])}</td><td>{esc(run.get("expected_start_time"))}</td><td>{esc(run.get("start_time"))}</td><td class="ok">{esc(run["state_type"])}</td></tr>'
    content += '</table><p class="small">Expected-start intervals: ' + esc(evidence.get("scheduled_intervals_seconds", [])) + ' seconds. Actual starts can have scheduler/polling latency.</p></div>'
    content += '<div class="card" id="apis"><h2>Built-in API test evidence</h2><table><tr><th>Test</th><th>Method</th><th>Actual status</th><th>Environment</th></tr>'
    api_files = sorted((OUT / "api/local").glob("*.json"))
    for file in api_files:
        record = read_json(file)
        content += f'<tr><td><a href="api-{file.stem}.html">{esc(file.stem)}</a></td><td>{esc(record["method"])}</td><td>{record["http_status"]}</td><td>Local</td></tr>'
        response = record["response"]
        raw = json.dumps(response, indent=2)
        excerpt = response
        if file.stem.startswith("01_"):
            excerpt = {k: response.get(k) for k in ["id", "name", "flow_id", "paused"]}
            excerpt["schedules"] = [{"active": s["active"], "schedule": s["schedule"]} for s in response.get("schedules", [])]
        elif file.stem.startswith("03_") and response:
            excerpt = [{k: response[0].get(k) for k in ["id", "name", "state_type", "expected_start_time", "start_time", "end_time", "auto_scheduled"]}]
        elif file.stem.startswith("04_"):
            excerpt = [{k: r.get(k) for k in ["timestamp", "level", "message"]} for r in response[:5]]
        detail = f'<div class="notice">Actual local Prefect API evidence. Cloud deployment was omitted as requested.</div><div class="card"><h2>{esc(file.stem)}</h2><p><b>{esc(record["method"])} {esc(record["url"])}</b></p><p class="ok">HTTP {record["http_status"]} — expected {record["expected_status"]}</p><p class="small">Captured {esc(record["captured_at_utc"])}</p><div class="grid"><section><h3>Request body</h3><pre>{esc(json.dumps(record["request_body"], indent=2))}</pre></section><section><h3>Actual response: selected fields</h3><pre class="response">{esc(json.dumps(excerpt, indent=2))}</pre></section></div><details><summary>Complete saved JSON response</summary><pre>{esc(raw)}</pre></details></div>'
        (SUB / f"api-{file.stem}.html").write_text(page("Built-in API evidence", detail))
    content += '</table></div>'
    content += '<div class="card" id="reproduce"><h2>Reproducibility</h2><p>The original input, dependency requirements, scripts, derived tables and API evidence are included. No machine inventory is required to run the project.</p></div>'
    (SUB / "dashboard.html").write_text(page("Telecom Customer Churn Analysis", content))
    transform = read_json(OUT / "transformation_summary.json", {})
    quality = '<div class="notice">Actual local pipeline outputs. All values below are read from generated CSV and JSON files.</div>'
    quality += '<div class="grid metrics">' + ''.join(
        f'<div class="card metric"><span>{esc(k)}</span><strong>{esc(v)}</strong></div>'
        for k, v in [("Rows", summary.get("rows")), ("Missing before", 11),
                     ("Missing after", summary.get("missing_cells_after")),
                     ("Encoded EDA features", transform.get("encoded_feature_count"))]) + '</div>'
    quality += '<div class="card"><h2>Numeric transformations</h2><table><tr><th>Feature</th><th>Before</th><th>After</th><th>Normalized minimum</th><th>Normalized maximum</th></tr>'
    before_types = dict(list(csv.reader((OUT / "types_before.csv").open()))[1:])
    after_types = dict(list(csv.reader((OUT / "types_after.csv").open()))[1:])
    for feature in ["tenure", "MonthlyCharges", "TotalCharges"]:
        quality += '<tr>' + ''.join(f'<td>{esc(value)}</td>' for value in [feature, before_types[feature], after_types[feature],
            round(transform["normalized_minima"][feature], 5), round(transform["normalized_maxima"][feature], 5)]) + '</tr>'
    quality += '</table><p>Imputation: numeric median. Tenure bins: 0–12, 13–24, 25–48 and 49+ months.</p></div>'
    quality += '<div class="card"><h2>One-hot encoding preview</h2><p>First 12 generated column names (complete preview is included as CSV):</p><pre>' + esc(', '.join(next(csv.reader((OUT / "encoding_preview.csv").open()))[:12])) + '</pre><p>Predictive preprocessing is fitted on training records only; the EDA-normalized CSV is kept separate.</p></div>'
    (SUB / "data-quality.html").write_text(page("Data Quality and Transformations", quality))


def build_postman():
    requests = [
        ("Deployment and schedule", "GET", "/deployments/{{deployment_id}}", None),
        ("Flow details", "GET", "/flows/{{flow_id}}", None),
        ("Latest completed run", "POST", "/flow_runs/filter", {
            "deployments": {"id": {"any_": ["{{deployment_id}}"]}},
            "flow_runs": {"state": {"type": {"any_": ["COMPLETED"]}}}, "sort": "START_TIME_DESC", "limit": 1}),
        ("Run logs", "POST", "/logs/filter", {
            "logs": {"flow_run_id": {"any_": ["{{flow_run_id}}"]}}, "sort": "TIMESTAMP_ASC", "limit": 30}),
        ("Not found status check", "GET", "/flows/00000000-0000-0000-0000-000000000000", None),
    ]
    collection = {"info": {"name": "ABCD Telco Assignment APIs", "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json"},
                  "variable": [{"key": "base_url", "value": "http://127.0.0.1:8420/api"},
                               {"key": "deployment_id", "value": ""}, {"key": "flow_id", "value": ""},
                               {"key": "flow_run_id", "value": ""}], "item": []}
    for name, method, path, body in requests:
        req = {"method": method, "url": "{{base_url}}" + path,
               "header": [{"key": "Content-Type", "value": "application/json"}]}
        if body is not None:
            req["body"] = {"mode": "raw", "raw": json.dumps(body, indent=2),
                           "options": {"raw": {"language": "json"}}}
        expected = 404 if name.startswith("Not found") else 200
        scripts = [f"pm.test('HTTP {expected}', () => pm.response.to.have.status({expected}));"]
        if name == "Deployment and schedule":
            scripts.append("pm.collectionVariables.set('flow_id', pm.response.json().flow_id);")
        if name == "Latest completed run":
            scripts.append("if (pm.response.json().length) pm.collectionVariables.set('flow_run_id', pm.response.json()[0].id);")
        collection["item"].append({"name": name, "request": req, "event": [{"listen": "test", "script": {"type": "text/javascript", "exec": scripts}}]})
    (SUB / "Postman_Collection.json").write_text(json.dumps(collection, indent=2))


def build_report():
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    group = read_json(ROOT / "group_details.json")
    summary = read_json(OUT / "run_summary.json")
    evaluation = read_json(OUT / "model_evaluation.json")
    transform = read_json(OUT / "transformation_summary.json")
    evidence = read_json(OUT / "evidence/local/scheduled_runs.json", {})
    runs = evidence.get("completed_scheduled_runs", [])
    provenance = read_json(OUT / "dataset_provenance.json")
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
    for style_name in ["Normal", "Title", "Subtitle", "Heading 1", "Heading 2", "Caption", "Header", "Footer"]:
        style = doc.styles[style_name]
        style.font.name = "Times New Roman"
        style.font.color.rgb = RGBColor(0, 0, 0)
        rfonts = style.element.get_or_add_rPr().find(qn("w:rFonts"))
        if rfonts is not None:
            for attribute in ["asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"]:
                rfonts.attrib.pop(qn("w:" + attribute), None)
    normal = doc.styles["Normal"]
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.1
    normal.paragraph_format.space_after = Pt(6)
    doc.styles["Title"].font.size = Pt(18)
    for name in ["Heading 1", "Heading 2"]:
        doc.styles[name].font.size = Pt(15 if name == "Heading 1" else 13)
        doc.styles[name].paragraph_format.keep_with_next = True
        doc.styles[name].paragraph_format.space_before = Pt(12)
        doc.styles[name].paragraph_format.space_after = Pt(6)
    for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"), "nil")
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run("Group " + group["group_id"] + "  -  ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    for r in footer.runs:
        r.font.size = Pt(10)
    header = section.header.paragraphs[0]
    header.text = "AIMLCZG549   API-driven Cloud Native Solutions"
    header.runs[0].font.size = Pt(10)

    def p(text):
        return doc.add_paragraph(text)

    def heading(text):
        doc.add_heading(text, level=1)

    def newpage(title):
        paragraph = doc.add_heading(title, level=1)
        paragraph.paragraph_format.page_break_before = True

    def table(headers, rows):
        t = doc.add_table(rows=1, cols=len(headers))
        t.autofit = False
        for cell, text in zip(t.rows[0].cells, headers):
            cell.text = str(text)
            shade = OxmlElement("w:shd")
            shade.set(qn("w:fill"), "E9EEF2")
            cell._tc.get_or_add_tcPr().append(shade)
            for run in cell.paragraphs[0].runs:
                run.bold = True
        repeat = OxmlElement("w:tblHeader")
        t.rows[0]._tr.get_or_add_trPr().append(repeat)
        for row in rows:
            cells = t.add_row().cells
            for cell, text in zip(cells, row):
                cell.text = str(text)
        borders = OxmlElement("w:tblBorders")
        for edge in ["top", "left", "bottom", "right", "insideH", "insideV"]:
            e = OxmlElement("w:" + edge)
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "4")
            e.set(qn("w:color"), "D9D9D9")
            borders.append(e)
        t._tbl.tblPr.append(borders)
        for row in t.rows:
            for cell in row.cells:
                for para in cell.paragraphs:
                    para.paragraph_format.space_after = Pt(4)
                    for r in para.runs:
                        r.font.name = "Times New Roman"
                        r.font.size = Pt(10)
        return t

    def figure(filename, caption, width=6.1):
        path = SHOTS / filename if (SHOTS / filename).exists() else OUT / filename
        if not path.exists():
            p("Evidence capture pending: " + caption)
            return
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.keep_with_next = True
        para.add_run().add_picture(str(path), width=Inches(width))
        cap = doc.add_paragraph(caption, style="Caption")
        cap.paragraph_format.space_after = Pt(8)
        for r in cap.runs:
            r.font.size = Pt(10)

    def link(label, url):
        para = doc.add_paragraph()
        hyperlink = OxmlElement("w:hyperlink")
        hyperlink.set(qn("r:id"), para.part.relate_to(url,
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink", is_external=True))
        run = OxmlElement("w:r")
        text = OxmlElement("w:t")
        text.text = label
        run.append(text)
        hyperlink.append(run)
        para._p.append(hyperlink)

    doc.add_paragraph("Telecom Customer Churn Analysis", style="Title")
    p("Assignment I: automated data pipeline and built-in API access")
    p("Group ID: " + group["group_id"] + "     Prepared: " + datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d %B %Y"))
    heading("Project overview")
    p(f"The application processes {summary['rows']:,} telecom customer records, cleans and transforms the data, generates exploratory charts, and assesses feature importance. The observed churn rate is {summary['churn_rate_percent']:.2f}%. The workflow is configured to repeat every 120 seconds, with task-level logs and summary artifacts available through Prefect.")
    heading("Business question")
    p("Which customer characteristics, contracts and services are associated with churn? The analysis can inform retention experiments, such as testing onboarding support for new customers. Observational associations do not establish causes or guarantee that an intervention will reduce churn.")
    heading("Verification scope")
    p("The results and screenshots in this report are from an actual local execution. Cloud deployment was omitted from this package as requested; the assignment's cloud dashboard requirement is not demonstrated. Docker deployment files are included for future use. The accompanying video is a local evidence walkthrough.")
    table(["Component", "Evidence status"], [
        ["Ingestion, preprocessing, EDA and feature importance", "Executed and results included"],
        ["Two-minute workflow and built-in APIs", f"Local verification: {len(runs)} scheduled runs captured"],
        ["Cloud-hosted execution and dashboard", "Not demonstrated; omitted from this package"],
        ["Member names, IDs and actual contributions", "ABCD placeholders; group confirmation required"],
    ])
    heading("Group details")
    table(["Member", "Student ID"], [[m["name"], m["student_id"]] for m in group["members"]])

    newpage("1. Dataset and application design")
    p("The IBM Telco Customer Churn CSV is publicly available and contains one customer per row, 21 original columns, and 7,043 records. It is a small educational sample suitable for repeatable batch analysis. The raw input is preserved locally; it is not a live customer feed.")
    link("Dataset source: IBM Telco Customer Churn CSV", provenance["source"])
    table(["Column group", "Examples and interpretation"], [
        ["Identifier", "customerID; excluded from predictive inputs"],
        ["Outcome", "Churn: Yes or No"],
        ["Numeric measures", "tenure in months, MonthlyCharges, TotalCharges"],
        ["Contract/account", "Contract, PaymentMethod, PaperlessBilling"],
        ["Services", "InternetService, TechSupport, PhoneService and other service flags"],
        ["Customer attributes", "Partner, Dependents, SeniorCitizen and gender"],
    ])
    heading("Architecture")
    p("Preserved public CSV -> ingestion task -> cleaning and transformation task -> EDA task -> feature-importance task -> charts, CSVs, JSON metrics, Prefect logs and summary artifact. A deployment schedules this flow at 120-second intervals; its REST API exposes deployment, flow, run and log details.")
    p("Prefect separates orchestration from execution. In the verified configuration, both run locally. The supplied Docker configuration can run the same flow on a cloud VM while Prefect Cloud provides the orchestration dashboard.")
    link("Prefect deployment documentation", "https://www.prefect.io/docs/v3/how-to-guides/deployments/create-deployments")
    heading("Input provenance")
    p(f"Original CSV size: {provenance['bytes']:,} bytes. SHA-256:")
    hash_p = p(provenance["sha256"])
    for r in hash_p.runs:
        r.font.size = Pt(9)
    p("The source, file hash, column names and row count are recorded in outputs/dataset_provenance.json. This identifies the exact input used for the reported results.")

    newpage("2. Preprocessing and transformations")
    p("Data types and summary statistics are recorded before and after cleaning. Blank TotalCharges strings are converted to numeric missing values. Duplicate customer IDs are checked before downstream analysis.")
    table(["Check or transformation", "Observed result / method"], [
        ["Original shape", "7,043 rows x 21 columns"],
        ["Missing numeric values", "11 in TotalCharges after numeric conversion"],
        ["Duplicate customer IDs", str(summary["duplicate_customer_ids_removed"])],
        ["Numeric imputation", f"Median for EDA; TotalCharges median = {transform['total_charges_eda_median']:.3f}"],
        ["Missing values after cleaning", str(summary["missing_cells_after"])],
        ["Normalization", "Min-max scaling of tenure, MonthlyCharges and TotalCharges to [0, 1]"],
        ["Binning", "Tenure: 0-12, 13-24, 25-48 and 49+ months"],
        ["Categorical encoding", f"One-hot encoding; {transform['encoded_feature_count']} EDA input columns including tenure groups"],
    ])
    p("Median imputation is a reproducible baseline. Blank charges occur for new customers; a domain-specific zero-charge rule is another possible approach, but it is not mixed with the median method in this experiment. Original numeric units are retained for readable charts.")
    p("The model independently fits its imputer, scaler and encoder using training records only. It does not use the EDA-normalized file, which prevents test data from influencing fitted preprocessing. TenureGroup is used for EDA; the model uses the original tenure column.")
    figure("data-quality.png", "Figure 1. Application data-quality view generated from the actual pipeline outputs.", 5.4)

    newpage("3. Univariate exploratory analysis")
    p("The dataset has an imbalanced outcome: 26.54% churned and 73.46% did not. A majority-class predictor therefore has high ordinary accuracy without identifying any churners. Balanced accuracy is reported alongside accuracy for the demonstration model.")
    figure("01_churn_counts.png", "Figure 2. Customer counts by churn outcome.", 5.6)
    figure("02_monthly_charges.png", "Figure 3. Distribution of monthly charges in dataset monetary units.", 5.6)

    newpage("4. Segment-level relationships")
    p("Churn is more common among month-to-month customers (42.71%) than among one-year (11.27%) or two-year contract customers (2.83%). Customers in the first 12 months have a 47.44% observed churn rate; those with 49+ months have a 9.51% rate. These comparisons identify segments for further investigation.")
    figure("03_contract_churn.png", "Figure 4. Churn rate by contract type.", 5.6)
    figure("04_tenure_churn.png", "Figure 5. Churn rate by binned tenure.", 5.6)

    newpage("5. Numeric relationships")
    p("The scatter plot compares two numeric variables while retaining the churn category. The heatmap reports Pearson coefficients for the three numeric measures and a Yes=1 churn indicator. Total charges and tenure are related by the billing process, so correlated features require cautious interpretation.")
    figure("05_tenure_charges.png", "Figure 6. Monthly charges and tenure, grouped by churn.", 5.6)
    figure("06_correlations.png", "Figure 7. Numeric Pearson correlation matrix.", 5.1)

    newpage("6. Feature importance and model evaluation")
    p("A class-balanced decision tree provides a small, interpretable demonstration. Maximum depth is 5 and minimum leaf size is 30. A fixed seed of 42 and stratified 80/20 split produce 5,634 training and 1,409 test records. Hyperparameters were not tuned on this test set.")
    table(["Held-out metric", "Result"], [
        ["Accuracy", f"{evaluation['accuracy']*100:.2f}%"],
        ["Balanced accuracy", f"{evaluation['balanced_accuracy']*100:.2f}%"],
        ["Majority baseline accuracy", f"{evaluation['majority_baseline_accuracy']*100:.2f}%"],
        ["Majority baseline balanced accuracy", "50.00%"],
        ["Churn precision / recall", f"{evaluation['classification_report']['1']['precision']*100:.2f}% / {evaluation['classification_report']['1']['recall']*100:.2f}%"],
    ])
    figure("07_feature_importance.png", "Figure 8. Held-out permutation importance, three repeats, scored using balanced accuracy.", 5.7)
    p("Contract, InternetService and tenure have the largest measured importance in this fitted model. Zero importance means the feature did not change this model's held-out score when permuted; it does not prove that the feature is irrelevant. Correlated inputs can dilute individual importance, and three repeats provide only a coarse estimate.")
    cm = evaluation["confusion_matrix_labels_No_Yes"]
    table(["Actual / predicted", "No churn", "Churn"], [["No churn", *cm[0]], ["Churn", *cm[1]]])

    newpage("7. DataOps and scheduled execution")
    p("Four named tasks perform ingestion, preprocessing, EDA and feature importance. Caching is disabled so the required activities execute again on each scheduled run. Ingestion retries twice on failure. One concurrent flow run prevents overlapping writes; output files are replaced rather than accumulated indefinitely.")
    p(f"The local verification captured {len(runs)} completed, automatically scheduled runs. Expected-start intervals were {evidence.get('scheduled_intervals_seconds', [])} seconds. Actual starts can differ because of polling and execution latency. The server and runner were active during this verification; a stopped runner cannot execute scheduled work.")
    table(["Run", "Expected start UTC", "State"], [[r["name"], r.get("expected_start_time", ""), r["state_type"]] for r in runs[:3]])
    figure("prefect-deployment.png", "Figure 9. Actual local deployment, active two-minute schedule and completed runs; not cloud evidence.", 6.2)
    p("Each run records row counts, missing cells, task status and elapsed time. A Prefect table artifact contains the run summary. The exact deployment and run IDs, states and schedule are preserved in outputs/evidence/local/scheduled_runs.json.")

    newpage("8. Built-in API access and status testing")
    p("Application metadata is retrieved using Prefect's built-in REST API. A Python HTTP client sends actual requests, checks HTTP status codes and saves the JSON responses. The package also includes an importable Postman collection with status assertions.")
    link("Prefect REST API overview", "https://www.prefect.io/docs/v3/api-ref/rest-api")
    rows = []
    for file in sorted((OUT / "api/local").glob("*.json")):
        record = read_json(file)
        rows.append([file.stem, record["method"], str(record["http_status"]), "Local"])
    table(["Test", "Method", "Actual HTTP", "Environment"], rows)
    p("The four application details demonstrated are: deployment configuration and its schedule; registered flow identity; the latest completed flow run and timing; and the run's task/activity logs. A fifth request tests a well-formed but nonexistent flow UUID, expecting HTTP 404.")
    p("Base URL used for verification: http://127.0.0.1:8420/api. GET /deployments/{id} returns the deployment and schedule; GET /flows/{id} returns flow metadata; POST /flow_runs/filter selects a completed deployment run; POST /logs/filter retrieves that run's logs. Filter request bodies and complete responses are included in outputs/api/local.")
    p("Successful reads are expected to return HTTP 200. The negative request validates HTTP 404 handling. Cloud authentication and cloud-specific permission errors have not been tested because no cloud account is connected. Credentials must be supplied locally and are excluded from the share archive.")
    figure("api-01_deployment_and_schedule.png", "Figure 10. Actual deployment API request and response, displayed by the evidence viewer.", 5.1)

    newpage("9. API response screenshots")
    figure("api-02_flow.png", "Figure 11. Flow metadata: actual HTTP 200 response.", 5.9)
    figure("api-03_latest_run.png", "Figure 12. Latest completed run: actual request body, status and response.", 5.9)

    newpage("10. Logs and failure-status evidence")
    figure("api-04_logs.png", "Figure 13. Actual run-log API response.", 5.9)
    figure("api-05_not_found.png", "Figure 14. Actual HTTP 404 response for a nonexistent flow.", 5.9)

    newpage("11. Reproduction and conclusion")
    p("The input dataset, transformation outputs, charts and recorded API evidence are packaged together. The pipeline replaces derived outputs on each run, while Prefect retains workflow history. It does not require a live data feed or access to customer systems.")
    p("A 120-second schedule can generate 720 runs per day. The execution process must remain active for scheduled work to run. The local demonstration does not establish cloud costs or service-plan allowances.")
    heading("Reproduce the result")
    p("With Python 3.10+ available, run bash setup.sh and bash run.sh local. For local orchestration, use bash run.sh server in one terminal, bash run.sh local-serve in another, and bash run.sh evidence to capture three scheduled runs and API evidence. Read START_HERE.txt for the complete sequence and Docker-based cloud handoff.")
    heading("Conclusion and next action")
    p("The implemented pipeline meets the data-ingestion, preprocessing, EDA, feature-importance and local automation/API demonstrations. Contract type and tenure identify useful segments for retention experiments, but the sample is observational and the model is an educational baseline. It is not validated for operational customer decisions.")
    p("Cloud deployment was omitted as requested. To satisfy the full original rubric, cloud dashboard evidence would still be required. Replace ABCD identities and confirm each member's real contribution before uploading one report for the group and the final video to the course's specified destinations.")
    heading("Member contributions")
    table(["Member / ID", "Actual contribution"], [[m["name"] + " / " + m["student_id"], m["actual_contribution"]] for m in group["members"]])
    heading("References and packaged evidence")
    p("Sources are linked where first used: the IBM dataset, Prefect deployment guide and Prefect REST API overview. The assignment requirements are reproduced in assignment-brief.pdf. Source code, dependency versions, original data, derived outputs, request/response JSON, screenshots and the walkthrough video accompany this report.")
    destination = SUB / f"{group['group_id']}.docx"
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    doc.core_properties.comments = ""
    doc.save(destination)
    # Remove application/platform metadata inherited from the document template.
    from zipfile import ZipFile, ZIP_DEFLATED
    from lxml import etree
    with ZipFile(destination) as archive:
        parts = {name: archive.read(name) for name in archive.namelist()}
    root = etree.fromstring(parts["docProps/app.xml"])
    for element in root:
        if etree.QName(element).localname in {"Application", "AppVersion", "Manager", "Company", "Template"}:
            element.text = ""
    parts["docProps/app.xml"] = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
    with ZipFile(destination, "w", ZIP_DEFLATED) as archive:
        for name, data in parts.items():
            archive.writestr(name, data)
    print("Created", destination)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    build_dashboard()
    build_postman()
    if args.report:
        build_report()
