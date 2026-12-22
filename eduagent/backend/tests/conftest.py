import os

os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite:////tmp/eduagent-test.db")
os.environ["REDIS_URL"] = os.environ.get("TEST_REDIS_URL", "")
os.environ.update(GROQ_API_KEY="test-key", GROQ_API_KEYS="", GOOGLE_CLIENT_ID="client-id", RESEND_API_KEY="", ENVIRONMENT="development", STATIC_DIR="")

import json  # noqa: E402

import httpx  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402
from agents import llm  # noqa: E402
from config import get_settings  # noqa: E402
from db.database import Base, engine  # noqa: E402
from services import cache  # noqa: E402
from tests import fake_groq  # noqa: E402


@pytest.fixture(autouse=True)
def clean_state():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    if get_settings().redis_url:
        cache._backend.flushdb()
    else:
        cache._backend = cache.Memory()


@pytest.fixture
def groq(monkeypatch):
    """Records every AI request. Set `.respond` to simulate failures."""

    class Groq:
        requests: list[dict] = []
        respond = None

        def handle(self, request: httpx.Request) -> httpx.Response:
            payload = json.loads(request.content)
            self.requests.append(payload)
            if self.respond:
                return self.respond(request, payload)
            return httpx.Response(200, json={"choices": [{"message": {"content": fake_groq.content_for(payload)}}], "usage": {"total_tokens": 100}})

    fake = Groq()
    fake.requests = []
    monkeypatch.setattr(llm, "_http", httpx.Client(transport=httpx.MockTransport(fake.handle)))
    return fake


@pytest.fixture
def no_ai(monkeypatch):
    monkeypatch.setattr(get_settings(), "groq_api_key", "")


def signed_in(email: str = "asha@example.com") -> TestClient:
    client = TestClient(main.app, headers={"X-Timezone": "Asia/Kolkata"})
    response = client.post("/api/auth/signup", json={"name": "Asha", "email": email, "password": "correct horse"})
    assert response.status_code == 201, response.text
    return client


@pytest.fixture
def client(groq):
    return signed_in()


@pytest.fixture
def other(client):
    return signed_in("ravi@example.com")
