from collections import Counter
from datetime import timedelta

import httpx

from agents import quiz_agent
from services import clock
from tests.test_plans import BIOLOGY, make_plan


def start(client, plan, **body):
    response = client.post(f"/api/plans/{plan}/quizzes", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def right_letter(question):
    return next(letter for letter, text in question["options"].items() if text.startswith("RIGHT"))


def take(client, quiz, wrong=0):
    for number, question in enumerate(quiz["questions"]):
        letter = right_letter(question)
        if number < wrong:
            letter = next(other for other in "ABCD" if other != letter)
        response = client.post(f"/api/quizzes/{quiz['id']}/answers", json={"question_id": question["id"], "selected": letter})
        assert response.status_code == 200, response.text
    return response.json()


def test_answers_stay_on_the_server_until_committed(client):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    quiz = start(client, plan)
    assert len(quiz["questions"]) == 5
    assert all("correct_answer" not in question and "explanation" not in question for question in quiz["questions"])
    question = quiz["questions"][0]
    letter = right_letter(question)
    wrong = next(other for other in "ABCD" if other != letter)
    after = client.post(f"/api/quizzes/{quiz['id']}/answers", json={"question_id": question["id"], "selected": wrong}).json()
    assert after["questions"][0]["correct_answer"] == letter
    assert "correct_answer" not in after["questions"][1]
    changed = client.post(f"/api/quizzes/{quiz['id']}/answers", json={"question_id": question["id"], "selected": letter}).json()
    assert changed["questions"][0]["selected"] == wrong


def test_second_model_drops_disputed_question_and_spares_feed_next_quiz(client, groq):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    before = len(groq.requests)
    first = start(client, plan)
    assert len(groq.requests) - before == 2  # one to write, one to check
    texts = {question["question"] for question in first["questions"]}
    assert not any("ribosome" in text for text in texts)  # question 3 failed the check
    take(client, first)
    assert start(client, plan)["id"] != first["id"]


def test_ready_questions_are_served_without_ai(client, groq):
    plan = make_plan(client, topics_text=BIOLOGY, daily_hours=1).json()["id"]
    first = start(client, plan)
    take(client, first, wrong=1)
    groq.requests.clear()
    second = start(client, plan)  # 4 spares left from a batch of 9, so one more batch is needed
    assert not {q["id"] for q in first["questions"]} & {q["id"] for q in second["questions"]}
    calls = len(groq.requests)
    take(client, second, wrong=1)
    start(client, plan)
    assert len(groq.requests) == calls  # third quiz comes entirely from the pool


def test_reload_resumes_the_open_quiz(client, groq):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    first = start(client, plan)
    calls = len(groq.requests)
    assert start(client, plan)["id"] == first["id"]
    assert len(groq.requests) == calls


def test_coins_are_paid_once(client):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    quiz = start(client, plan)
    assert take(client, quiz)["result"] == {"score": 100.0, "correct": 5, "total": 5, "coins_earned": 75}
    take(client, quiz)
    assert client.get("/api/auth/me").json()["coins"] == 75


def test_missed_questions_come_back_and_get_mastered(client, monkeypatch):
    plan = make_plan(client, topics_text=BIOLOGY, days=90).json()["id"]
    take(client, start(client, plan), wrong=2)
    assert client.get(f"/api/plans/{plan}/revision").json()["due"] == 0
    assert client.post(f"/api/plans/{plan}/quizzes", json={"kind": "revision"}).status_code == 404
    day = clock.today()
    for gap in (1, 3, 7, 16, 35):
        day += timedelta(days=gap)
        for module in ("services.clock", "services.progress", "routers.quizzes"):
            monkeypatch.setattr(f"{module}.today", lambda day=day: day)
        assert client.get(f"/api/plans/{plan}/revision").json()["due"] == 2
        take(client, start(client, plan, kind="revision"))
        assert client.get(f"/api/plans/{plan}/revision").json()["due"] == 0
    assert client.get(f"/api/plans/{plan}/revision").json()["mastered"] == 2


def test_streak_needs_tasks_and_three_quizzes(client):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    for task in ("concepts", "practice"):
        client.put(f"/api/plans/{plan}/today", json={"task": task, "done": True})
    for number in range(3):
        assert client.get(f"/api/plans/{plan}/today").json()["streak"] == 0
        take(client, start(client, plan), wrong=number)
    data = client.get(f"/api/plans/{plan}/today").json()
    assert data["complete"] and data["streak"] == 1
    report = client.get(f"/api/plans/{plan}/progress").json()
    assert report["questions"] == 15 and report["accuracy"] == 80.0
    assert report["heatmap"][-1] == {"date": clock.today().isoformat(), "steps": 5, "complete": True, "recovered": False}
    assert client.post(f"/api/plans/{plan}/recover-streak").status_code == 400


def test_advice_is_cached_until_the_next_quiz(client, groq):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    take(client, start(client, plan), wrong=2)
    groq.requests.clear()
    first = client.get(f"/api/plans/{plan}/advice").json()
    assert first["source"] == "ai" and first["feedback"]
    assert client.get(f"/api/plans/{plan}/advice").json() == first
    client.get(f"/api/plans/{plan}/progress")
    assert len(groq.requests) == 1


def test_ai_outage(client, groq):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    groq.respond = lambda request, payload: httpx.Response(429, headers={"retry-after": "30"}, json={"error": {"message": "secret provider detail org_123"}})
    response = client.post(f"/api/plans/{plan}/quizzes", json={})
    assert response.status_code == 503
    assert "org_123" not in response.text and "busy" in response.json()["detail"]
    used = client.get("/api/auth/me").json()["ai"]["used"]
    assert used == 1  # the failed attempt is refunded; only the plan counted


def test_correct_answers_are_spread_evenly():
    counts = Counter(quiz_agent.shuffled("right", ["a", "b", "c"])[1] for _ in range(4000))
    assert all(850 < counts[letter] < 1150 for letter in "ABCD")


def test_weak_questions_are_rejected():
    good = {"question": "What does DNA polymerase do?", "correct": "Adds nucleotides", "wrong": ["Cuts DNA", "Unwinds DNA", "Joins fragments"], "explanation": "It extends the new strand."}
    assert quiz_agent.usable(good, [])
    assert not quiz_agent.usable(good, ["What does DNA polymerase do?"])
    assert not quiz_agent.usable(good | {"wrong": ["Cuts DNA", "cuts  dna", "Joins"]}, [])
    assert not quiz_agent.usable(good | {"wrong": ["Cuts DNA", "All of the above", "Joins"]}, [])
    assert not quiz_agent.usable(good | {"explanation": "Option B is correct here."}, [])
    assert not quiz_agent.is_repeat("What is 12 + 7 in base 5?", ["What is 13 + 9 in base 5?"])
