"""The rules of play. The player only ever sees what `view` returns."""

from __future__ import annotations

from .domain import WORDS, Attempt, Persona, Play, Puzzle, letters


class Game:
    """One persona's sitting. Right answers fill the grid; each word gets one attempt."""

    def __init__(self, puzzle: Puzzle, persona: Persona) -> None:
        self.persona = persona
        self._words = {w.id: w for w in puzzle.words}
        self._filled: dict[tuple[int, int], str] = {}
        self._attempts: list[Attempt] = []
        self._streak = 0

    @property
    def gave_up(self) -> bool:
        return self._streak >= self.persona.patience

    @property
    def over(self) -> bool:
        return self.gave_up or len(self._attempts) == WORDS

    @property
    def open_words(self) -> list[str]:
        done = {a.word for a in self._attempts}
        return [w for w in self._words if w not in done]

    def view(self) -> list[dict]:
        """Clues and known letters for the words still open. Never includes an answer."""
        return [
            {
                "word": id,
                "clue": self._words[id].clue,
                "letters": "".join(
                    self._filled.get(cell, "_") for cell in self._words[id].placement.cells()
                ),
            }
            for id in self.open_words
        ]

    def attempt(self, word: str, guess: str) -> Attempt:
        if self.over or word not in self.open_words:
            raise ValueError(f"{word} cannot be attempted now")
        target = self._words[word].placement
        guess = letters(guess)
        result = Attempt(word, guess, guess == target.answer)
        self._attempts.append(result)
        self._streak = 0 if result.correct else self._streak + 1
        if result.correct:
            self._filled.update(zip(target.cells(), target.answer, strict=True))
        return result

    def result(self) -> Play:
        return Play(self.persona.name, tuple(self._attempts), self.gave_up)
