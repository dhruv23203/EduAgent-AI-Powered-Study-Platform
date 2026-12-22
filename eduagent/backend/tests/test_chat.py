import io

import pytest

from agents.coach_agent import in_crisis
from tests.test_plans import BIOLOGY, make_plan


def send(client, message, **data):
    files = data.pop("files", None)
    response = client.post("/api/chat/messages", data={"message": message} | data, files=files)
    assert response.status_code == 200, response.text
    return response.json()


def test_conversation_is_saved_and_continues(client, groq):
    first = send(client, "What do mitochondria do?")
    send(client, "And why?", thread_id=first["thread"]["id"])
    assert [message["role"] for message in groq.requests[-1]["messages"]] == ["system", "user", "assistant", "user"]
    thread = client.get(f"/api/chat/threads/{first['thread']['id']}").json()
    assert len(thread["messages"]) == 4


def test_tutor_uses_the_learners_notes(client, groq):
    plan = make_plan(client, topics_text=BIOLOGY + "\nThe Golgi apparatus packages proteins for secretion.").json()["id"]
    send(client, "How are proteins packaged?", plan_id=plan)
    assert "Golgi apparatus packages" in groq.requests[-1]["messages"][-1]["content"]


def test_coach_answers_stress_about_questions(client, groq):
    """The old keyword filter refused this because it contains 'answer' and 'question'."""
    send(client, "I am stressed and can't answer any question", mode="coach")
    assert "study coach" in groq.requests[-1]["messages"][0]["content"]


@pytest.mark.parametrize("text", ["I want to kill myself", "I don't want to live anymore", "thinking about suicide", "main marna chahta hu", "मैं मरना चाहता हूं"])
def test_crisis_always_gets_help_even_without_ai(client, no_ai, groq, text):
    for mode in ("academic", "coach"):
        assert "14416" in send(client, text, mode=mode)["messages"][1]["content"]
    assert not groq.requests


def test_ordinary_study_talk_is_not_a_crisis():
    for text in ("kill the process with SIGKILL", "How do I end this loop?", "this exam is killing me lol", "programmed cell death"):
        assert not in_crisis(text)


def test_attachments(client, groq):
    files = [("files", ("notes.txt", io.BytesIO(b"Osmosis moves water across a membrane."), "text/plain"))]
    assert send(client, "", files=files)["messages"][0]["attachments"] == ["notes.txt"]
    assert "Osmosis" in groq.requests[-1]["messages"][-1]["content"]
    image = [("files", ("q.jpg", io.BytesIO(b"\xff\xd8\xff" + b"0" * 50), "image/jpeg"))]
    send(client, "solve", files=image)
    assert groq.requests[-1]["messages"][-1]["content"][1]["image_url"]["url"].startswith("data:image/jpeg")


def test_no_ai_is_reported_honestly(client, no_ai):
    response = client.post("/api/chat/messages", data={"message": "Explain osmosis"})
    assert response.status_code == 503 and response.json()["code"] == "off"
