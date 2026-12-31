"""Player: a ReAct agent. Each turn it reads the board, thinks, then fills in some words.

It keeps no state. Everything it knows arrives in the message, and answers never do.
A small model is used because it knows less beyond the news it is shown.
"""

from __future__ import annotations

import json

from ..bus import Skill
from ..llm import LLM, Reply

MODEL = "openai/gpt-oss-20b"
PER_TURN = 3
SYSTEM = f"""You are a newspaper reader solving a crossword about one day's news.
You know only what you read that day: the full stories in `read_in_full`, and for everything
else nothing beyond the lines in `headlines`. If neither tells you, you do not know it.

Each turn:
1. thought: look at the open clues, your reading and the letters filled in so far. One or two
   short sentences.
2. guesses: up to {PER_TURN} words, the ones you are surest of first.

`letters` shows the word's length, with _ for unknown letters. A guess must fit it exactly.
You get one attempt per word. Correct words fill in letters that help with others, so leave
hard ones for later. If you have no idea for a word and nothing better is left, guess ""."""

CLOSED_BOOK = """Solve these crossword clues from general knowledge. `letters` shows each
word's length. Give one guess per clue, or "" if you do not know. Keep thought to one line."""


class Guess(Reply):
    word: str
    answer: str


class Turn(Reply):
    thought: str
    guesses: list[Guess]


class Player:
    def __init__(self, llm: LLM) -> None:
        self._llm = llm

    def skills(self) -> list[Skill]:
        return [
            Skill("player", "take_turn", "Plays one turn as a given reader", self.turn),
            Skill("player", "closed_book", "Tries the clues with no news at all", self.closed),
        ]

    def turn(self, data: dict) -> dict:
        # Reading goes first and never changes, so Groq can reuse it between turns.
        reading = json.dumps(data["reading"], ensure_ascii=False)
        now = json.dumps({"so_far": data["so_far"], "open": data["open"]}, ensure_ascii=False)
        return self._llm.ask(
            MODEL, f"{SYSTEM}\n\nWhat you read today:\n{reading}", now, Turn, 1200
        ).model_dump()

    def closed(self, data: dict) -> dict:
        return self._llm.ask(
            MODEL, CLOSED_BOOK, json.dumps(data, ensure_ascii=False), Turn, 1200
        ).model_dump()
