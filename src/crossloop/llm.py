"""Groq client built for the free plan: paced, cached and typed.

Every reply is cached on disk by its exact request, so a run that dies on the daily
limit picks up where it stopped without paying for the same calls twice.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections import deque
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


class Pacer:
    """Keeps one model under its per-minute request and token limits."""

    def __init__(self, rpm: int = 10, tpm: int = 8000, clock=time.monotonic, sleep=time.sleep):
        self.rpm, self.tpm, self._clock, self._sleep = rpm, tpm, clock, sleep
        self._sent: deque[list[float]] = deque()  # [time, tokens]

    def wait(self, tokens: int) -> list[float]:
        """Block until `tokens` more would fit, then reserve them."""
        while True:
            now = self._clock()
            while self._sent and now - self._sent[0][0] >= 60:
                self._sent.popleft()
            used = sum(t for _, t in self._sent)
            if not self._sent or (len(self._sent) < self.rpm and used + tokens <= self.tpm):
                self._sent.append([now, tokens])
                return self._sent[-1]
            self._sleep(60 - (now - self._sent[0][0]) + 0.05)


class Groq:
    def __init__(self, key: str, cache: Path, http: httpx.Client | None = None, sleep=time.sleep):
        self._http = http or httpx.Client(timeout=90)
        self._headers = {"Authorization": f"Bearer {key}"}
        self._cache = cache
        self._sleep = sleep
        self._pacers: dict[str, Pacer] = {}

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
            content = self._post({**body, "seed": 7 + attempt})
            try:
                parsed = reply.model_validate_json(content)
            except ValidationError:
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(parsed.model_dump_json())
            return parsed
        raise LLMError(f"{model} did not return a valid {reply.__name__} in 3 tries")

    def _post(self, body: dict) -> str:
        model = body["model"]
        pacer = self._pacers.setdefault(model, Pacer(sleep=self._sleep))
        prompt = sum(len(m["content"]) for m in body["messages"]) // 4
        for attempt in range(5):
            slot = pacer.wait(prompt + body["max_completion_tokens"])
            try:
                r = self._http.post(URL, headers=self._headers, json=body)
            except httpx.TransportError:
                self._sleep(2**attempt)
                continue
            if r.status_code == 429:
                wait = float(r.headers.get("retry-after", 20))
                if wait > LONGEST_WAIT:
                    raise LLMError(
                        f"{model}: daily limit reached, retry in {wait / 60:.0f} min. "
                        "Run the same command again then; finished calls are cached."
                    )
                self._sleep(wait + 1)
                continue
            if r.status_code >= 500:
                self._sleep(2**attempt)
                continue
            if r.status_code == 400 and "json_validate_failed" in r.text:
                return ""  # the model broke the schema; ask() tries again
            if r.is_error:
                raise LLMError(f"{model}: HTTP {r.status_code}: {r.text[:300]}")
            data = r.json()
            slot[1] = data.get("usage", {}).get("total_tokens", slot[1])
            return re.sub(
                r"<think>.*?</think>",
                "",
                data["choices"][0]["message"]["content"] or "",
                flags=re.S,
            )
        raise LLMError(f"{model}: still failing after 5 tries")
