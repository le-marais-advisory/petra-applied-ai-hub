"""POST /api/ask: answers the hub's Ask box through the Claude API.

The page sends {"prompt": "..."} (the question plus the hub's own context) and gets {"text": "..."}.
Logs who asked and token counts, never the question or the answer.
"""
import logging
from functools import lru_cache

import anthropic
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import User, current_user
from app.ratelimit import HourlyLimiter
from app.settings import Settings, get_settings

log = logging.getLogger("hub.ask")
router = APIRouter(prefix="/api")

SYSTEM = (
    "You are Ask Applied AI on Petra Funds Group's internal Applied AI Hub. "
    "Answer only questions about using AI tools, Petra workflows, training, requests and the "
    "hub itself, using only the hub context in the user's message. If a question is outside "
    "that, or the answer isn't in the context, say so briefly and point to the request form."
)
REFUSAL_TEXT = "I can't help with that one here. Use the request form, or ask Aaron or Trent."
UNREACHABLE = "Ask couldn't reach Claude. Try again, or open the question in Claude."


class AskIn(BaseModel):
    prompt: str = ""


class AskOut(BaseModel):
    text: str


@lru_cache
def get_client() -> anthropic.AsyncAnthropic:
    return anthropic.AsyncAnthropic()  # reads ANTHROPIC_API_KEY


@lru_cache
def get_limiter() -> HourlyLimiter:
    return HourlyLimiter(get_settings().hub_max_per_hour)


@router.post("/ask", response_model=AskOut)
async def ask(
    body: AskIn,
    user: User = Depends(current_user),
    settings: Settings = Depends(get_settings),
    client: anthropic.AsyncAnthropic = Depends(get_client),
    limiter: HourlyLimiter = Depends(get_limiter),
) -> AskOut:
    if not limiter.allow(user.key):
        raise HTTPException(429, "You've asked a lot this hour. Try again later or open the question in Claude.")
    prompt = body.prompt.strip()
    if not prompt or len(prompt) > settings.hub_max_prompt_chars:
        raise HTTPException(400, "The question is empty or too long.")

    try:
        response = await client.beta.messages.create(
            model=settings.hub_model,
            max_tokens=4000,
            system=SYSTEM,
            output_config={"effort": settings.hub_effort},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.RateLimitError:
        raise HTTPException(503, "Ask is busy right now. Try again in a minute.")
    except anthropic.APIStatusError as e:
        log.error("Claude API error %s (request %s)", e.status_code, e.response.headers.get("request-id"))
        raise HTTPException(502, UNREACHABLE)
    except anthropic.APIConnectionError:
        log.error("Claude API connection error")
        raise HTTPException(502, UNREACHABLE)

    log.info("ask user=%s model=%s in=%s out=%s stop=%s", user.key, response.model,
             response.usage.input_tokens, response.usage.output_tokens, response.stop_reason)

    if response.stop_reason == "refusal":
        return AskOut(text=REFUSAL_TEXT)
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    return AskOut(text=text or "No answer came back. Try again, or open the question in Claude.")
