"""Claude (Anthropic Messages API) explainer, standard library only.

Reads ANTHROPIC_API_KEY. The model never computes anything: it receives the facts the engine computed and must
cite them. Its reply is then run through check_answer; any uncited or invented number is rejected.

STATUS: written against the public Messages API spec and covered by unit tests with a fake transport.
It has NOT been run against the live API (no key was available when this was built).
"""
from __future__ import annotations

import json
import os
import urllib.request

from .explain import check_answer

API_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-sonnet-4-5"  # override with ANTHROPIC_MODEL

SYSTEM = (
    "You are the finance copilot for an ecommerce founder. Answer ONLY from the FACTS provided. "
    "Every number you write must be copied exactly from a fact and be followed by its id in square brackets, like [F3]. "
    "Never compute new numbers, never estimate, never use outside knowledge. If the facts do not answer the question, say so. "
    "Plain language, under 120 words."
)


class UnverifiedAnswer(Exception):
    pass


def build_request(question: str, facts: list[dict], model: str | None = None) -> dict:
    lines = "\n".join(f"[{f['id']}] {f['label']}: {f['display']}" for f in facts)
    return {"model": model or os.environ.get("ANTHROPIC_MODEL", DEFAULT_MODEL), "max_tokens": 400, "system": SYSTEM,
            "messages": [{"role": "user", "content": f"FACTS:\n{lines}\n\nQUESTION: {question}"}]}


def _http_post(url: str, headers: dict, payload: dict, timeout: float) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https URL)
        return json.loads(r.read().decode())


def ask_claude(question: str, facts: list[dict], api_key: str | None = None, model: str | None = None, post=None, timeout: float = 60) -> dict:
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set; use the template explainer (pnl.explain) instead.")
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    resp = (post or _http_post)(API_URL, headers, build_request(question, facts, model), timeout)
    text = "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text").strip()
    problems = check_answer(text, facts)
    if problems:
        raise UnverifiedAnswer(f"Rejected Claude answer: {problems}")
    return {"text": text, "facts": facts, "source": "claude", "verified": True}
