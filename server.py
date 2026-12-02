"""Small web UI and API for dwell-vision.

  python -m uvicorn server:api --reload
then open http://127.0.0.1:8000
"""
import re
import shutil
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

import app as pipeline

api = FastAPI(title="dwell-vision")
WORK_DIR = Path(tempfile.gettempdir()) / "dwell-vision"
WORK_DIR.mkdir(exist_ok=True)
_detector = None


def get_detector():
    """Load the YOLO detector once and reuse it for every request."""
    global _detector
    if _detector is None:
        _detector = pipeline.load_detector("ultralytics", None)
    return _detector


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>dwell-vision</title>
<style>body{font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem}
table{border-collapse:collapse;margin:1rem 0}td,th{border:1px solid #888;padding:.3rem .8rem}
video{max-width:100%}</style></head><body>
<h1>dwell-vision</h1>
<p>Upload a short video. Each person gets an ID and the time they spend in the zone.</p>
<input type="file" id="f" accept="video/*"> <button id="go">Analyze</button>
<p id="status"></p><div id="out"></div>
<script>
document.getElementById("go").onclick = async () => {
  const file = document.getElementById("f").files[0];
  const status = document.getElementById("status");
  if (!file) { status.textContent = "Choose a video first."; return; }
  status.textContent = "Analyzing, this can take a while...";
  const form = new FormData(); form.append("video", file);
  try {
    const res = await fetch("/api/analyze", { method: "POST", body: form });
    if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
    const data = await res.json();
    const rows = Object.entries(data.dwell_seconds).map(
      ([id, s]) => "<tr><td>#" + id + "</td><td>" + s.toFixed(1) + " s</td></tr>").join("");
    document.getElementById("out").innerHTML =
      "<table><tr><th>Person</th><th>Time in zone</th></tr>" + (rows || "<tr><td colspan=2>No one in the zone</td></tr>") +
      "</table><video controls src='" + data.video_url + "'></video><p><a href='" + data.video_url + "' download>Download video</a></p>";
    status.textContent = "Done.";
  } catch (e) { status.textContent = "Error: " + e.message; }
};
</script></body></html>"""


@api.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@api.post("/api/analyze")
def analyze(video: UploadFile = File(...)):
    """Run the tracking pipeline on an uploaded video."""
    job_id = uuid.uuid4().hex
    source = WORK_DIR / f"{job_id}_in.mp4"
    target = WORK_DIR / f"{job_id}_out.mp4"
    with source.open("wb") as handle:
        shutil.copyfileobj(video.file, handle)
    try:
        summary = pipeline.process_video(str(source), str(target), get_detector())
    except Exception as error:
        raise HTTPException(status_code=422, detail=f"Could not process the video: {error}") from error
    finally:
        source.unlink(missing_ok=True)
    return {"dwell_seconds": {str(k): round(v, 2) for k, v in summary.items()}, "video_url": f"/api/video/{job_id}"}


@api.get("/api/video/{job_id}")
def get_video(job_id: str):
    if not re.fullmatch(r"[0-9a-f]{32}", job_id):
        raise HTTPException(status_code=404, detail="Not found")
    path = WORK_DIR / f"{job_id}_out.mp4"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(path, media_type="video/mp4")
