"""Groq client built for the free plan: patient, cached and typed.

It sends straight away and waits only when Groq says to, for as long as Groq says. Limits
differ between accounts and change often, so none are written down here.

Every reply is cached on disk by its exact request, so a run that dies on the daily
limit picks up where it stopped without paying for the same calls twice.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Protocol, TypeVar

import httpx
from pydantic import BaseModel, ConfigDict, ValidationError

URL = "https://api.groq.com/openai/v1/chat/completions"
LONGEST_WAIT = 120  # seconds; a longer retry-after means the daily limit is gone


class Reply(BaseModel):
    """Base for structured replies. Strict schemas need closed objects."""

    model_config = ConfigDict(extra="forbid")


T = TypeVar("T", bound=Reply)


class LLMError(RuntimeError):
    pass


class LLM(Protocol):
    def ask(self, model: str, system: str, user: str, reply: type[T], max_tokens: int) -> T: ...


def wait_asked(r: httpx.Response) -> float:
    """Seconds Groq wants us to wait, from the header or from "try again in 1m2.5s"."""
    if header := r.headers.get("retry-after"):
        return float(header)
    # Browsers can hide the header from a web page, but not the message.
    if not (found := re.search(r"try again in ((?:[\d.]+(?:ms|h|m|s))+)", r.text)):
        return 10.0
    unit = {"h": 3600, "m": 60, "s": 1, "ms": 0.001}
    parts = re.findall(r"([\d.]+)(ms|h|m|s)", found[1])
    return sum(float(n) * unit[u] for n, u in parts)


class Groq:
    def __init__(
        self,
        key: str,
        cache: Path,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        notice: Callable[[str], None] = print,
    ):
        self._http = http or httpx.Client(timeout=90)
        self._headers = {"Authorization": f"Bearer {key}"}
        self._cache, self._sleep, self._notice = cache, sleep, notice

    def ask(self, model: str, system: str, user: str, reply: type[T], max_tokens: int) -> T:
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.4,
            "seed": 7,
            "max_completion_tokens": max_tokens,
            "reasoning_effort": "low",
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": reply.__name__,
                    "strict": True,
                    "schema": reply.model_json_schema(),
                },
            },
        }
        if model.startswith("qwen/"):
            body["reasoning_format"] = "hidden"
        key = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        path = self._cache / f"{key}.json"
        if path.exists():
            return reply.model_validate_json(path.read_text())
        for attempt in range(3):
            # More room each time, in case the last reply was cut off before it finished.
            room = max_tokens + attempt * 1000
            content = self._post({**body, "seed": 7 + attempt, "max_completion_tokens": room})
            try:
                parsed = reply.model_validate_json(content)
            except ValidationError:
                self._notice(f"{model} sent an unusable reply, asking again")
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(parsed.model_dump_json())
            return parsed
        raise LLMError(f"{model} did not return a valid {reply.__name__} in 3 tries")

    def _post(self, body: dict) -> str:
        model = body["model"]
        for attempt in range(10):
            try:
                r = self._http.post(URL, headers=self._headers, json=body)
            except httpx.TransportError:
                self._sleep(min(2**attempt, 30))
                continue
            if r.status_code == 429:
                wait = wait_asked(r)
                if wait > LONGEST_WAIT:
                    raise LLMError(
                        f"{model}: daily limit reached, retry in {wait / 60:.0f} min. "
                        "Run the same command again then; finished calls are cached."
                    )
                self._sleep(wait + 0.5)
                continue
            if r.status_code >= 500:
                self._sleep(min(2**attempt, 30))
                continue
            if r.status_code == 400 and "json_validate_failed" in r.text:
                return ""  # the model broke the schema; ask() tries again
            if r.is_error:
                raise LLMError(f"{model}: HTTP {r.status_code}: {r.text[:300]}")
            content = r.json()["choices"][0]["message"]["content"] or ""
            return re.sub(r"<think>.*?</think>", "", content, flags=re.S)
        raise LLMError(f"{model}: still failing after 10 tries")
