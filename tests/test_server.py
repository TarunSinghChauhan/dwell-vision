import cv2
import numpy as np
import pytest
import supervision as sv

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402


def fake_detector():
    state = {"i": 0}

    def detect(frame, conf):
        x = 100 + state["i"] * 8
        state["i"] += 1
        return sv.Detections(
            xyxy=np.array([[x, 200, x + 60, 360]], dtype=float),
            confidence=np.array([0.9]),
            class_id=np.array([0]),
        )

    return detect


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "get_detector", fake_detector)
    return TestClient(server.api)


def make_video(path, frames=30):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (640, 480))
    for _ in range(frames):
        writer.write(np.zeros((480, 640, 3), np.uint8))
    writer.release()


def test_index_serves_the_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "dwell-vision" in response.text


def test_analyze_returns_dwell_times_and_a_video(client, tmp_path):
    video = tmp_path / "in.mp4"
    make_video(video)
    with video.open("rb") as handle:
        response = client.post("/api/analyze", files={"video": ("in.mp4", handle, "video/mp4")})
    assert response.status_code == 200
    body = response.json()
    assert body["dwell_seconds"]
    assert all(seconds > 0 for seconds in body["dwell_seconds"].values())
    assert client.get(body["video_url"]).status_code == 200


def test_analyze_rejects_a_file_that_is_not_a_video(client):
    response = client.post("/api/analyze", files={"video": ("x.mp4", b"not a video", "video/mp4")})
    assert response.status_code == 422


def test_video_endpoint_rejects_bad_ids(client):
    assert client.get("/api/video/..%2Fsecret").status_code == 404
    assert client.get("/api/video/" + "0" * 32).status_code == 404
