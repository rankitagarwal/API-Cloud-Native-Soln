"""Captioned video walkthrough of actual results and local application evidence."""
from pathlib import Path
import textwrap
import subprocess
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
SUB = ROOT / "submission"
SHOTS = SUB / "screenshots"


def font(size):
    for path in ["/System/Library/Fonts/Supplemental/Arial.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


slides = [
    (SHOTS / "dashboard.png", "Telecom Customer Churn Analysis", "Group ABCD. Actual local results and API evidence. Cloud deployment was omitted as requested."),
    (SHOTS / "data-quality.png", "Ingestion and preprocessing", "7,043 records; 11 blank numeric charges converted and imputed. Numeric scaling, tenure bins and encoding exported."),
    (ROOT / "outputs/03_contract_churn.png", "Contract type and churn", "Observed churn: month-to-month 42.71%, one year 11.27%, two years 2.83%. Association does not establish cause."),
    (ROOT / "outputs/04_tenure_churn.png", "Tenure groups and churn", "Observed churn declines from 47.44% in months 0-12 to 9.51% at 49+ months. Retention experiments could investigate these segments."),
    (ROOT / "outputs/06_correlations.png", "Numeric relationships", "Pearson correlations cover tenure, charges and the Yes=1 churn indicator. Correlated variables require cautious interpretation."),
    (ROOT / "outputs/07_feature_importance.png", "Feature importance", "A small decision tree uses a stratified held-out test split. Balanced accuracy is 75.70%; importance is measured by permutation."),
    (SHOTS / "prefect-runs.png", "Real two-minute scheduled runs", "Prefect executes ingestion, transformations, EDA and importance every 120 seconds. Caching is disabled; one run executes at a time."),
    (SHOTS / "prefect-deployment.png", "Workflow orchestration", "This is the actual local deployment. Logs, task states and run-summary artifacts support monitoring; it is not cloud evidence."),
    (SHOTS / "api-01_deployment_and_schedule.png", "API detail 1: deployment and schedule", "The Python HTTP client calls the built-in deployment endpoint and records its actual HTTP 200 response."),
    (SHOTS / "api-02_flow.png", "API detail 2: registered flow", "The built-in flow endpoint returns the flow identity. No mock response or custom metadata service is used."),
    (SHOTS / "api-03_latest_run.png", "API detail 3: completed run", "A POST filter selects the latest completed deployment run and returns its state and timing information."),
    (SHOTS / "api-04_logs.png", "API detail 4: activity logs", "The logs endpoint returns activity associated with the completed run. Full request/response JSON accompanies the report."),
    (SHOTS / "api-05_not_found.png", "Negative API test", "A nonexistent flow UUID correctly returns HTTP 404. Status assertions are included in the Postman collection."),
    (None, "Submission scope and group details", "Cloud deployment was omitted as requested; the cloud requirement is not demonstrated. Replace ABCD identities and confirm actual member contributions before submission."),
]

if __name__ == "__main__":
    output = SUB / "Local_Demo.mp4"
    process = subprocess.Popen([
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo",
        "-pix_fmt", "rgb24", "-s", "1280x720", "-r", "1", "-i", "pipe:0",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-vf", "fps=24",
        "-map_metadata", "-1", "-metadata", "encoder=", "-fflags", "+bitexact",
        "-bsf:v", "filter_units=remove_types=6", "-movflags", "+faststart", str(output)], stdin=subprocess.PIPE)
    for index, (path, title, caption) in enumerate(slides, 1):
        frame = Image.new("RGB", (1280, 720), "#edf1f4")
        draw = ImageDraw.Draw(frame)
        draw.rectangle((0, 0, 1280, 104), fill="#12384b")
        draw.text((30, 16), title, fill="white", font=font(29))
        draw.text((30, 62), f"AIMLCZG549 / Group ABCD / Local evidence / {index:02d} of {len(slides)}", fill="#c6dce6", font=font(18))
        if path is not None and path.exists():
            image = Image.open(path).convert("RGB")
            image.thumbnail((1232, 490), Image.Resampling.LANCZOS)
            frame.paste(image, ((1280-image.width)//2, 112+(490-image.height)//2))
        else:
            draw.multiline_text((70, 245), "Cloud deployment was omitted as requested.\nThe included report documents local verification.\nReplace ABCD with your final group details.", fill="#12384b", font=font(30), spacing=22)
        draw.rectangle((0, 610, 1280, 720), fill="white")
        draw.multiline_text((30, 630), "\n".join(textwrap.wrap(caption, width=105)), fill="#172b3a", font=font(21), spacing=7)
        for _ in range(10):
            process.stdin.write(frame.tobytes())
    process.stdin.close()
    if process.wait():
        raise SystemExit("Video encoding failed")
    print("Created", output, "(140 seconds, captioned local walkthrough)")
