"""Seats the three personas and runs their games. The only code that knows both sides."""

from __future__ import annotations

from .agents.player import PER_TURN
from .bus import Bus
from .domain import PERSONAS, Article, Persona, Play, Puzzle, letters
from .game import Game

NAME = "table"


def reading_for(persona: Persona, news: list[Article]) -> dict:
    """Full stories on the persona's own topic, bare headlines for the rest."""
    return {
        "read_in_full": [
            {"headline": a.title, "story": a.text} for a in news if a.topic == persona.topic
        ],
        "headlines": [a.title for a in news if a.topic != persona.topic],
    }


def fits(guess: str, pattern: str) -> str:
    """The guess as letters, or blank if it could not be written into the squares."""
    guess = letters(guess)
    ok = len(guess) == len(pattern) and all(
        p in ("_", g) for g, p in zip(guess, pattern, strict=True)
    )
    return guess if ok else ""


def play(bus: Bus, puzzle: Puzzle, persona: Persona, news: list[Article]) -> Play:
    """ReAct loop: the board goes out, a thought and some guesses come back, repeat."""
    game = Game(puzzle, persona)
    reading = reading_for(persona, news)
    so_far: list[dict] = []
    while not game.over:
        turn = bus.send(
            NAME,
            "take_turn",
            f"{puzzle.id}/{persona.name}",
            {"reader": persona.name, "reading": reading, "so_far": so_far, "open": game.view()},
        )
        guesses = [g for g in turn["guesses"] if g["word"] in game.open_words][:PER_TURN]
        if not guesses:  # stuck: count the next open word as a blank so the game moves on
            guesses = [{"word": game.open_words[0], "answer": ""}]
        for g in guesses:
            if game.over or g["word"] not in game.open_words:
                continue
            pattern = next(v["letters"] for v in game.view() if v["word"] == g["word"])
            attempt = game.attempt(g["word"], fits(g["answer"], pattern))
            verdict = "right" if attempt.correct else "wrong" if attempt.guess else "blank"
            so_far.append({"word": attempt.word, "guess": attempt.guess, "result": verdict})
    return game.result()


def play_all(bus: Bus, puzzle: Puzzle, news: list[Article]) -> list[Play]:
    return [play(bus, puzzle, persona, news) for persona in PERSONAS]


def solved_without_news(bus: Bus, puzzle: Puzzle) -> int:
    """How many words the player gets with no news: a leak check, never used for learning."""
    board = {v["word"]: v for v in Game(puzzle, PERSONAS[0]).view()}
    turn = bus.send(NAME, "closed_book", f"{puzzle.id}/closed-book", {"open": list(board.values())})
    answers = {w.id: w.candidate.answer for w in puzzle.words}
    return len(
        {g["word"] for g in turn["guesses"] if letters(g["answer"]) == answers.get(g["word"])}
    )
