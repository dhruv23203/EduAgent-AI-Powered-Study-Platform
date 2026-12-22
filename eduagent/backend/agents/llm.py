"""Groq client: shared budgets, key failover, response cache, schema-checked JSON."""

import hashlib
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from config import get_settings
from services import cache

log = logging.getLogger("eduagent.ai")
_http = httpx.Client(timeout=httpx.Timeout(60, connect=5), limits=httpx.Limits(max_connections=20))

MESSAGES = {
    "off": "AI features are not switched on for this site yet.",
    "busy": "Our AI tutor is busy right now. Please try again in a minute.",
    "app_limit": "EduAgent has reached its AI limit for today. Everything else still works, and AI is back tomorrow.",
    "user_limit": "You have used all of today's AI requests. They reset at midnight UTC.",
    "bad_output": "The AI answer did not pass our quality check. Please try again.",
}


class AIError(RuntimeError):
    """Carries a message that is safe to show to a learner."""

    def __init__(self, code: str) -> None:
        super().__init__(MESSAGES[code])
        self.code = code


def available() -> bool:
    return bool(get_settings().ai_keys)


def _day() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def usage(user_id: str) -> dict[str, Any]:
    limit = get_settings().ai_user_daily_limit
    used = int(cache.get(f"ai:user:{user_id}:{_day()}") or 0)
    return {"available": available(), "used": min(used, limit), "limit": limit}


def _spend(user_id: str) -> None:
    """Count before calling, so parallel requests cannot slip past the limit."""
    settings, day = get_settings(), _day()
    if cache.count(f"ai:user:{user_id}:{day}", 172_800) > settings.ai_user_daily_limit:
        raise AIError("user_limit")
    if cache.count(f"ai:app:{day}", 172_800) > settings.ai_daily_request_budget:
        cache.count(f"ai:user:{user_id}:{day}", 172_800, -1)
        raise AIError("app_limit")


def _refund(user_id: str) -> None:
    cache.count(f"ai:user:{user_id}:{_day()}", 172_800, -1)
    cache.count(f"ai:app:{_day()}", 172_800, -1)


def _post(payload: dict[str, Any]) -> str:
    settings = get_settings()
    model = payload["model"]
    for key in settings.ai_keys:
        cooldown = f"ai:cooldown:{hashlib.sha256(key.encode()).hexdigest()[:12]}:{model}"
        if cache.get(cooldown):
            continue
        started = time.monotonic()
        try:
            response = _http.post(
                f"{settings.groq_base_url}/chat/completions", headers={"Authorization": f"Bearer {key}"}, json=payload
            )
        except httpx.HTTPError as exc:
            log.warning("ai request failed: %s", type(exc).__name__)
            continue
        if response.status_code == 200:
            body = response.json()
            log.info("ai model=%s tokens=%s ms=%d", model, body.get("usage", {}).get("total_tokens"), (time.monotonic() - started) * 1000)
            content = (body["choices"][0]["message"].get("content") or "").strip()
            if not content:
                raise AIError("bad_output")
            return content
        # Provider details go to the log, never to the learner.
        log.error("ai status=%s model=%s body=%s", response.status_code, model, response.text[:300])
        if response.status_code == 429:
            try:
                wait = float(response.headers.get("retry-after", 60))
            except ValueError:
                wait = 60
            cache.put(cooldown, 1, int(min(max(wait, 1), 3600)) + 1)
        elif response.status_code == 401:
            cache.put(cooldown, 1, 600)
        elif response.status_code == 400 and "json" in response.text:
            raise AIError("bad_output")
    raise AIError("busy")


def complete(
    user_id: str,
    system: str,
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    max_tokens: int = 2000,
    temperature: float = 0.3,
    effort: str = "low",
    schema: dict[str, Any] | None = None,
    cache_seconds: int = 0,
) -> str:
    if not available():
        raise AIError("off")
    settings = get_settings()
    model = model or settings.groq_model
    payload: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system}, *messages],
        "temperature": temperature,
        "max_completion_tokens": max_tokens,
    }
    if "gpt-oss" in model:
        payload |= {"reasoning_effort": effort, "include_reasoning": False}
    elif "qwen" in model:
        payload |= {"reasoning_effort": "none"}
    if schema:
        payload["response_format"] = {"type": "json_schema", "json_schema": {"name": "result", "strict": True, "schema": schema}}

    cache_key = "ai:response:" + hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    if cache_seconds and (hit := cache.get(cache_key)):
        return hit
    _spend(user_id)
    try:
        content = _post(payload)
    except AIError as exc:
        if exc.code == "busy":
            _refund(user_id)
        raise
    if cache_seconds:
        cache.put(cache_key, content, cache_seconds)
    return content


def complete_json(user_id: str, system: str, prompt: str, schema: dict[str, Any], **options: Any) -> dict[str, Any]:
    content = complete(user_id, system, [{"role": "user", "content": prompt}], schema=schema, **options)
    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise AIError("bad_output") from exc
    if not isinstance(result, dict):
        raise AIError("bad_output")
    return result


def obj(**properties: Any) -> dict[str, Any]:
    """A strict JSON schema object: every field required, nothing extra."""
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def arr(items: dict[str, Any]) -> dict[str, Any]:
    return {"type": "array", "items": items}


STR = {"type": "string"}
