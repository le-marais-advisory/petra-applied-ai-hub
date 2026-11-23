"""Tests for the hub app. Claude is never called: the client is replaced with a fake."""
import base64
import json
from types import SimpleNamespace

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ratelimit import HourlyLimiter
from app.routers import ask as ask_mod
from app.settings import Settings, get_settings

USER = {"x-ms-client-principal-name": "someone@petrafundsgroup.com"}
TENANT = "11111111-1111-1111-1111-111111111111"


def principal(tenant=TENANT, roles=()):
    claims = [{"typ": "http://schemas.microsoft.com/identity/claims/tenantid", "val": tenant}]
    claims += [{"typ": "roles", "val": r} for r in roles]
    blob = {"auth_typ": "aad", "name_typ": "name", "role_typ": "roles", "claims": claims}
    return base64.b64encode(json.dumps(blob).encode()).decode()


def reply(text="Use the request form.", stop="end_turn"):
    return SimpleNamespace(
        model="claude-opus-5-5", stop_reason=stop,
        usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        content=[SimpleNamespace(type="text", text=text)],
    )


class FakeClient:
    def __init__(self, result=None, error=None):
        self.calls, self.result, self.error = [], result or reply(), error
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def setup():
    state = {"client": FakeClient(), "settings": Settings(), "limiter": HourlyLimiter(30)}
    app.dependency_overrides[ask_mod.get_client] = lambda: state["client"]
    app.dependency_overrides[get_settings] = lambda: state["settings"]
    app.dependency_overrides[ask_mod.get_limiter] = lambda: state["limiter"]
    yield state, TestClient(app)
    app.dependency_overrides.clear()


def test_health_and_page(setup):
    _, c = setup
    assert c.get("/healthz").text == "ok"
    page = c.get("/")
    assert page.status_code == 200 and "Applied AI Hub" in page.text
    assert 'src="config.js"' in page.text
    cfg = c.get("/config.js")
    assert cfg.headers["content-type"].startswith("application/javascript")
    assert '"askEndpoint": "/api/ask"' in cfg.text
    assert page.headers["cache-control"] == "no-store"
    assert page.headers["x-content-type-options"] == "nosniff"


def test_ask_requires_sign_in(setup):
    state, c = setup
    r = c.post("/api/ask", json={"prompt": "hi"})
    assert r.status_code == 401 and r.json() == {"error": "Sign-in required."}
    assert state["client"].calls == []


def test_ask_answers_and_sends_expected_request(setup):
    state, c = setup
    r = c.post("/api/ask", json={"prompt": "  How do I get access?  "}, headers=USER)
    assert r.status_code == 200 and r.json() == {"text": "Use the request form."}
    call = state["client"].calls[0]
    assert call["model"] == "claude-opus-5-5"
    assert call["output_config"] == {"effort": "low"}
    assert call["fallbacks"] == "default"
    assert call["messages"] == [{"role": "user", "content": "How do I get access?"}]
    assert r.headers["cache-control"] == "no-store"


def test_ask_bad_input(setup):
    state, c = setup
    assert c.post("/api/ask", content="not json", headers={**USER, "content-type": "application/json"}).status_code == 400
    assert c.post("/api/ask", json={"prompt": "   "}, headers=USER).status_code == 400
    assert c.post("/api/ask", json={"prompt": "x" * 40_001}, headers=USER).status_code == 400
    assert state["client"].calls == []


def test_ask_refusal(setup):
    state, c = setup
    state["client"] = FakeClient(result=reply(text="", stop="refusal"))
    assert c.post("/api/ask", json={"prompt": "q"}, headers=USER).json()["text"] == ask_mod.REFUSAL_TEXT


def test_ask_claude_errors(setup):
    state, c = setup
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    state["client"] = FakeClient(error=anthropic.APIConnectionError(request=req))
    assert c.post("/api/ask", json={"prompt": "q"}, headers=USER).status_code == 502


def test_rate_limit(setup):
    state, c = setup
    state["limiter"] = HourlyLimiter(2)
    codes = [c.post("/api/ask", json={"prompt": "q"}, headers=USER).status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    other = {"x-ms-client-principal-name": "other@petrafundsgroup.com"}
    assert c.post("/api/ask", json={"prompt": "q"}, headers=other).status_code == 200


def test_limiter_window():
    lim = HourlyLimiter(1, window=10)
    assert lim.allow("a", now=0) and not lim.allow("a", now=5) and lim.allow("a", now=11)


def test_me_reads_claims_and_roles(setup):
    _, c = setup
    r = c.get("/api/me", headers={**USER, "x-ms-client-principal": principal(roles=["Reviewer"])})
    assert r.json()["tenant"] == TENANT and r.json()["roles"] == ["Reviewer"]
    assert r.json()["claims_received"] is True


def test_wrong_tenant_refused(setup):
    state, c = setup
    state["settings"] = Settings(allowed_tenant_id=TENANT)
    ok = {**USER, "x-ms-client-principal": principal()}
    bad = {**USER, "x-ms-client-principal": principal(tenant="22222222-2222-2222-2222-222222222222")}
    assert c.get("/api/me", headers=ok).status_code == 200
    assert c.get("/api/me", headers=bad).status_code == 401
