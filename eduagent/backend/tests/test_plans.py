import io
from datetime import date, timedelta

import pytest

from agents.plan_agent import build_schedule, normalize, topics_from_text
from services import clock

BIOLOGY = """BIO101 Course Syllabus
Credits: 4
Unit 1: Cell structure and functions of organelles
Unit 2: Photosynthesis, respiration
Unit 3: Genetics: DNA, inheritance, mutations
Unit 4: SQL
Text books
"""


def make_plan(client, days=30, **data):
    form = {"subject": "Biology", "exam_date": (clock.today() + timedelta(days=days)).isoformat(), "daily_hours": 3} | data
    return client.post("/api/plans", data=form)


def topics(count, subtopics=3):
    return normalize([{"name": f"Topic {i}", "difficulty": "Medium", "weight": 5, "subtopics": [{"name": f"Part {i}.{j}", "focus": []} for j in range(subtopics)]} for i in range(count)])


def test_local_extraction_reads_the_real_subject():
    found = topics_from_text(BIOLOGY)
    names = [topic["name"] for topic in found]
    assert names == ["Cell structure and functions of organelles", "Photosynthesis, respiration", "Genetics", "SQL"]
    assert [sub["name"] for sub in found[2]["subtopics"]] == ["DNA", "inheritance", "mutations"]


@pytest.mark.parametrize("days", [1, 2, 6, 7, 8, 30, 90, 365])
@pytest.mark.parametrize("hours", [1, 4, 12])
@pytest.mark.parametrize("count", [1, 5, 20])
def test_schedule_always_fits_and_covers_everything(days, hours, count):
    start = date(2027, 1, 1)
    plan = build_schedule(topics(count), start, start + timedelta(days=days), hours)
    assert [day["date"] for day in plan] == [(start + timedelta(days=i)).isoformat() for i in range(days)]
    covered = {tuple(unit) for day in plan for session in day["sessions"] for unit in session.get("units", [])}
    assert len(covered) == count * 3
    assert all(day["sessions"] and sum(s["hours"] for s in day["sessions"]) <= hours + 0.2 for day in plan)


def test_heavier_topics_get_more_time():
    rows = topics(4)
    rows[2]["weight"] = 10
    plan = build_schedule(rows, date(2027, 1, 1), date(2027, 2, 1), 2)
    time = {row["name"]: sum(1 for day in plan for s in day["sessions"] if s["topic"] == row["name"] and s["kind"] == "learn") for row in rows}
    assert max(time, key=time.get) == "Topic 2"


def test_plan_costs_one_ai_request(client, groq):
    response = make_plan(client, topics_text=BIOLOGY)
    assert response.status_code == 201, response.text
    assert len(groq.requests) == 1
    detail = client.get(f"/api/plans/{response.json()['id']}").json()
    assert detail["topics"] == ["Cell Biology", "Genetics"]
    assert len(detail["days"]) == 30


def test_plan_works_without_ai_and_says_so(client, no_ai):
    response = make_plan(client, subject="", topics_text=BIOLOGY).json()
    assert "Genetics" in response["topics"]
    assert "AI was not available" in response["warning"]


def test_never_invents_topics_without_input(client, no_ai):
    assert make_plan(client, subject="").status_code == 422
    assert make_plan(client, subject="Botany").status_code == 422


def test_bad_inputs(client):
    assert make_plan(client, days=0).status_code == 422
    assert make_plan(client, days=400).status_code == 422
    assert make_plan(client, daily_hours=20).status_code == 422
    files = {"syllabus": ("x.pdf", io.BytesIO(b"%PDF-1.4 broken"), "application/pdf")}
    form = {"exam_date": (clock.today() + timedelta(days=9)).isoformat(), "daily_hours": 2}
    assert client.post("/api/plans", data=form, files=files).status_code == 422
    files = {"syllabus": ("x.bin", io.BytesIO(b"\xff\xfe\x00\x81" * 50), "application/octet-stream")}
    assert client.post("/api/plans", data=form, files=files).status_code == 415
    files = {"syllabus": ("big.txt", io.BytesIO(b"a" * (11 * 1024 * 1024)), "text/plain")}
    assert client.post("/api/plans", data=form, files=files).status_code == 413


def test_photo_of_a_syllabus(client, groq):
    form = {"exam_date": (clock.today() + timedelta(days=9)).isoformat(), "daily_hours": 2}
    response = client.post("/api/plans", data=form, files={"syllabus": ("page.png", io.BytesIO(b"\x89PNG\r\n" + b"0" * 100), "image/png")})
    assert response.status_code == 201, response.text
    assert "qwen" in groq.requests[0]["model"]


def test_today_tasks_and_reschedule(client, monkeypatch):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    first = client.put(f"/api/plans/{plan}/today", json={"task": "concepts", "done": True}).json()
    assert first["concepts"] and first["days_done"] == 1 and first["missed_days"] == 0
    assert client.put(f"/api/plans/{plan}/today", json={"task": "concepts", "done": True}).status_code == 200
    studied = [tuple(unit) for session in first["day"]["sessions"] for unit in session["units"]]

    later = clock.today() + timedelta(days=5)
    for module in ("services.clock", "services.progress", "routers.plans"):
        monkeypatch.setattr(f"{module}.today", lambda: later)
    assert client.get(f"/api/plans/{plan}/today").json()["missed_days"] == 4
    days = client.post(f"/api/plans/{plan}/reschedule").json()["days"]
    assert [day["day"] for day in days] == list(range(1, len(days) + 1))
    assert len({day["date"] for day in days}) == len(days) == 30
    upcoming = {tuple(unit) for day in days if day["date"] >= later.isoformat() for s in day["sessions"] for unit in s.get("units", [])}
    assert not upcoming & set(studied) and len(upcoming) == 3


def test_exports(client):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    assert "Day 1" in client.get(f"/api/plans/{plan}/export/plan.txt").text
    client.post(f"/api/plans/{plan}/quizzes", json={})
    assert client.get(f"/api/plans/{plan}/export/flashcards.csv").text.count("RIGHT") == 5
