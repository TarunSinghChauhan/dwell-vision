# dwell-vision

Measure how long people stay inside a zone of a video, built on Roboflow's open-source
[`supervision`](https://github.com/roboflow/supervision) and
[`trackers`](https://github.com/roboflow/trackers). No API key needed.

![demo](demo.gif)

**Pipeline:** detect people with YOLO, track them with ByteTrack, check PolygonZone membership, and accumulate per-person dwell time.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate          # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Command line

```bash
python app.py --source in.mp4 --target out.mp4
```

The output video shows boxes, person IDs and seconds in the zone. The last line printed is the total time per person.

- Without `--zone`, the zone is the central area of the frame. Set your own with four `x,y` corners:
  `--zone 100,300 700,300 700,650 100,650`
- `--backend roboflow` uses a Roboflow-hosted model instead (needs `ROBOFLOW_API_KEY` and `pip install inference`).

## Web UI

```bash
python -m uvicorn server:api --reload
```

Open http://127.0.0.1:8000, upload a short video, and get a table with each person's time in the zone plus the annotated video.

The FastAPI backend has two endpoints: `POST /api/analyze` runs the pipeline on an uploaded video, and `GET /api/video/{id}` returns the annotated result. Some browsers cannot play the output codec in the page, so the page also offers a download link.

## Tests

```bash
python -m pytest
```

The dwell-time logic in `dwell/tracker.py` needs no model, so it is tested directly. The web layer is tested with a fake detector, so the tests need no model download.

## Project layout

- `app.py`: command-line tool and the `process_video` pipeline
- `server.py`: FastAPI web UI and API
- `dwell/tracker.py`: per-person dwell-time counter
- `tests/`: unit tests

## Notes

- `ByteTrack` now lives in the separate `trackers` package, not in `supervision`, so this project uses `ByteTrackTracker` from `trackers`.
- Only the `person` class (COCO class 0) is tracked.
