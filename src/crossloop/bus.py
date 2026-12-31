"""How the agents talk: A2A (Agent2Agent) 1.0 messages over an in-process bus.

A2A normally runs over HTTP between separate services. All our agents live in one
process, so we keep its message format and agent cards but skip the network. Moving an
agent into its own service later would mean replacing `Bus.send`, not the agents.

The bus keeps every message, so a run can prove what each agent was and was not told.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

PROTOCOL = "1.0"
Handler = Callable[[dict], dict]


@dataclass(frozen=True)
class Skill:
    agent: str
    name: str
    description: str
    handle: Handler


class Bus:
    def __init__(
        self, transcript: Path | None = None, listen: Callable[[dict], None] | None = None
    ) -> None:
        self._skills: dict[str, Skill] = {}
        self._transcript = transcript
        self._listen = listen
        self._count = 0
        self.log: list[dict] = []
        if transcript:
            transcript.parent.mkdir(parents=True, exist_ok=True)
            transcript.write_text("")

    def register(self, *skills: Skill) -> None:
        self._skills |= {s.name: s for s in skills}

    def cards(self) -> list[dict]:
        """A2A agent cards: who is on the bus and what each one can do."""
        agents: dict[str, list[Skill]] = {}
        for s in self._skills.values():
            agents.setdefault(s.agent, []).append(s)
        return [
            {
                "name": agent,
                "description": skills[0].description,
                "version": "1.0.0",
                "supportedInterfaces": [
                    {
                        "url": f"inproc://{agent}",
                        "protocolBinding": "INPROC",
                        "protocolVersion": PROTOCOL,
                    }
                ],
                "capabilities": {},
                "defaultInputModes": ["application/json"],
                "defaultOutputModes": ["application/json"],
                "skills": [
                    {"id": s.name, "name": s.name, "description": s.description, "tags": [agent]}
                    for s in skills
                ],
            }
            for agent, skills in agents.items()
        ]

    def send(self, sender: str, skill: str, context: str, data: dict) -> dict:
        """Ask the agent that owns `skill`, and return the data in its answer."""
        target = self._skills[skill]
        self._record("ROLE_USER", sender, target, context, data)
        answer = target.handle(data)
        self._record("ROLE_AGENT", target.agent, target, context, answer)
        return answer

    def _record(self, role: str, sender: str, skill: Skill, context: str, data: dict) -> None:
        self._count += 1
        message = {
            "messageId": f"m{self._count}",
            "contextId": context,
            "role": role,
            "parts": [{"data": data, "mediaType": "application/json"}],
            "metadata": {"from": sender, "agent": skill.agent, "skill": skill.name},
        }
        message = json.loads(json.dumps(message))  # a frozen copy, and proof it is plain JSON
        self.log.append(message)
        if self._listen:
            self._listen(message)
        if self._transcript:
            with self._transcript.open("a") as f:
                f.write(json.dumps(message) + "\n")
