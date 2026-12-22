import base64
import json
import time
from pathlib import Path

from fastapi.testclient import TestClient

import main
from config import Settings, get_settings
from routers import auth as auth_routes
from services import mailer, security
from tests.test_plans import BIOLOGY, make_plan
from tests.test_quizzes import start


def test_every_data_route_needs_a_session(client):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    quiz = start(client, plan)["id"]
    public = {"/api/auth/config", "/api/auth/signup", "/api/auth/login", "/api/auth/google", "/api/auth/logout", "/api/auth/forgot", "/api/auth/reset", "/api/health", "/api/ready"}
    stranger = TestClient(main.app)
    checked = 0
    for path, methods in main.app.openapi()["paths"].items():
        if path in public:
            continue
        url = path.replace("{plan_id}", str(plan)).replace("{run_id}", quiz).replace("{thread_id}", "x")
        for method in methods:
            assert stranger.request(method, url).status_code == 401, f"{method} {path}"
            checked += 1
    assert checked >= 20


def test_learners_cannot_reach_each_other(client, other):
    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    quiz = start(client, plan)
    thread = client.post("/api/chat/messages", data={"message": "hello"}).json()["thread"]["id"]
    for method, url in [
        ("GET", f"/api/plans/{plan}"), ("DELETE", f"/api/plans/{plan}"), ("GET", f"/api/plans/{plan}/today"), ("GET", f"/api/plans/{plan}/progress"),
        ("GET", f"/api/plans/{plan}/revision"), ("GET", f"/api/plans/{plan}/export/plan.txt"), ("POST", f"/api/plans/{plan}/reschedule"),
        ("GET", f"/api/quizzes/{quiz['id']}"), ("GET", f"/api/chat/threads/{thread}"), ("DELETE", f"/api/chat/threads/{thread}"),
    ]:
        assert other.request(method, url).status_code == 404, url
    answer = {"question_id": quiz["questions"][0]["id"], "selected": "A"}
    assert other.post(f"/api/quizzes/{quiz['id']}/answers", json=answer).status_code == 404
    assert other.post("/api/chat/messages", data={"message": "hi", "thread_id": thread}).status_code == 404


def test_forged_google_token_is_rejected(client):
    forged = "x." + base64.urlsafe_b64encode(json.dumps({"email": "asha@example.com"}).encode()).decode() + ".x"
    assert TestClient(main.app).post("/api/auth/google", json={"credential": forged}).status_code == 401


def test_google_sign_in_takes_over_unproven_password(client, monkeypatch):
    monkeypatch.setattr(auth_routes.id_token, "verify_oauth2_token", lambda *args: {"sub": "g1", "email": "Asha@example.com", "email_verified": True})
    google = TestClient(main.app)
    assert google.post("/api/auth/google", json={"credential": "ok"}).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert TestClient(main.app).post("/api/auth/login", json={"email": "asha@example.com", "password": "correct horse"}).status_code == 401


def test_sessions(client, monkeypatch):
    cookie = client.cookies[security.COOKIE]
    body, signature = cookie.strip('"').split(".")
    tampered = base64.urlsafe_b64encode(json.dumps({"sub": "someone", "ver": 0, "exp": 9e9}).encode()).decode()
    assert security.read_token(f"{tampered}.{signature}") is None
    assert security.read_token(f"{body}.é") is None
    expired = time.time() + 31 * 86400
    monkeypatch.setattr(security.time, "time", lambda: expired)
    assert client.get("/api/auth/me").status_code == 401


def test_logout_everywhere(client):
    second = TestClient(main.app)
    assert second.post("/api/auth/login", json={"email": "ASHA@example.com ", "password": "correct horse"}).status_code == 200
    client.post("/api/auth/logout-everywhere")
    assert second.get("/api/auth/me").status_code == 401


def test_login_is_rate_limited(client):
    stranger = TestClient(main.app)
    codes = [stranger.post("/api/auth/login", json={"email": "asha@example.com", "password": "guess"}).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10 and codes[10:] == [429] * 2


def test_password_reset(client, monkeypatch):
    assert client.post("/api/auth/forgot", json={"email": "asha@example.com"}).status_code == 404
    sent = []
    monkeypatch.setattr(get_settings(), "resend_api_key", "key")
    monkeypatch.setattr(mailer, "send", lambda to, subject, text: sent.append(text))
    known = client.post("/api/auth/forgot", json={"email": "asha@example.com"}).json()
    assert client.post("/api/auth/forgot", json={"email": "nobody@example.com"}).json() == known
    assert len(sent) == 1
    token = sent[0].split("token=")[1].split()[0]
    fresh = TestClient(main.app)
    assert fresh.post("/api/auth/reset", json={"token": token, "password": "a new password"}).status_code == 200
    assert client.get("/api/auth/me").status_code == 401
    assert fresh.post("/api/auth/reset", json={"token": token, "password": "a new password"}).status_code == 400


def test_delete_account_removes_everything(client):
    from db.database import Base, SessionLocal

    plan = make_plan(client, topics_text=BIOLOGY).json()["id"]
    start(client, plan)
    client.post("/api/chat/messages", data={"message": "hello", "plan_id": plan})
    assert client.request("DELETE", "/api/auth/me", json={"confirm": "wrong"}).status_code == 400
    assert client.request("DELETE", "/api/auth/me", json={"confirm": "asha@example.com"}).status_code == 204
    with SessionLocal() as db:
        for table in Base.metadata.sorted_tables:
            assert db.execute(table.select()).first() is None, table.name


def test_production_stays_closed_until_setup_is_finished(monkeypatch):
    unsafe = Settings(_env_file=None, environment="production", auth_secret="short", database_url="sqlite://", redis_url="")
    problems = unsafe.production_problems()
    assert [problem.split()[0] for problem in problems] == ["AUTH_SECRET", "DATABASE_URL", "REDIS_URL"]
    monkeypatch.setattr(main, "setup_problems", problems)
    visitor = TestClient(main.app)
    for path in ("/api/health", "/api/auth/config", "/api/plans"):
        response = visitor.get(path)
        assert response.status_code == 503 and "REDIS_URL must be set" in response.json()["detail"]
    assert visitor.post("/api/auth/signup", json={"name": "A", "email": "a@example.com", "password": "correct horse"}).status_code == 503


def test_ai_limit_per_learner(client, groq, monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_user_daily_limit", 2)
    codes = [client.post("/api/chat/messages", data={"message": f"question {i}"}).status_code for i in range(3)]
    assert codes == [200, 200, 429] and len(groq.requests) == 2


def test_day_follows_the_learners_clock(client):
    client.headers["X-Timezone"] = "Pacific/Kiritimati"
    ahead = make_plan(client, days=9, topics_text=BIOLOGY).json()["start_date"]
    client.headers["X-Timezone"] = "Pacific/Pago_Pago"
    behind = make_plan(client, days=9, topics_text=BIOLOGY).json()["start_date"]
    assert ahead > behind


def test_client_ip_uses_only_the_header_the_host_controls(monkeypatch):
    from starlette.requests import Request

    from services.security import client_ip

    headers = [(b"x-forwarded-for", b"1.1.1.1"), (b"cf-connecting-ip", b"2.2.2.2")]
    request = Request({"type": "http", "headers": headers, "client": ("3.3.3.3", 1)})
    assert client_ip(request) == "3.3.3.3"
    monkeypatch.setattr(get_settings(), "client_ip_header", "cf-connecting-ip")
    assert client_ip(request) == "2.2.2.2"


def test_vercel_needs_only_secrets():
    settings = Settings(_env_file=None, vercel=True, vercel_project_production_url="eduagent.vercel.app")
    assert settings.is_production
    assert settings.app_url == "https://eduagent.vercel.app"
    assert settings.client_ip_header == "x-vercel-forwarded-for"
    assert settings.max_request_mb == 4
    assert Settings(_env_file=None, vercel=True, app_url="https://mine.in", vercel_project_production_url="x.vercel.app").app_url == "https://mine.in"


def test_vercel_pages_send_the_same_security_policy():
    config = json.loads((Path(__file__).parents[3] / "vercel.json").read_text())
    headers = {row["key"]: row["value"] for row in config["services"]["site"]["headers"][0]["headers"]}
    assert headers["Content-Security-Policy"] == main.CSP
