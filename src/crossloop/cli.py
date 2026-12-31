"""Command line: train, final and bench."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

from . import bench, report
from .agents import register_all
from .bus import Bus
from .creator import Creator, Mind
from .llm import LLM, Groq, LLMError
from .news import NewsError, WorldNews
from .planner import NoLayoutError
from .table import play_all, solved_without_news

ROUNDS = 5
CHECKER = Path("starter/check_puzzle.py")


class Workshop:
    """Paths and services shared by the commands."""

    def __init__(self, llm: LLM, news, root: Path = Path(".")) -> None:
        self.llm, self.news, self.root = llm, news, root
        self.mind_file = root / "runs/creator.json"

    def bus(self, name: str) -> Bus:
        # Transcripts quote whole stories, so they stay in the ignored cache.
        bus = Bus(self.root / f".cache/transcripts/{name}.jsonl")
        register_all(bus, self.llm)
        return bus

    def train(self, days: list[str], seed: int = 0) -> list[dict]:
        bus = self.bus("train")
        report.write_json(self.root / "runs/agent_cards.json", bus.cards())
        creator = Creator(bus, Mind(), seed)
        entries: list[dict] = []
        for n, day in enumerate(days, 1):
            entry = self._sitting(bus, creator, f"round-{n}", day, "runs/train", learn=True)
            entries.append(entry)
            report.write_json(self.root / "runs/improvement_log.json", entries)
            (self.root / "improvement_log.md").write_text(report.improvement_log(entries))
        creator.mind.save(self.mind_file)
        return entries

    def final(self, days: list[str], seed: int = 0) -> tuple[list[dict], list[dict]]:
        mind = Mind.load(self.mind_file)
        if repeated := set(days) & set(mind.seen):
            raise SystemExit(f"The creator already trained on {sorted(repeated)}; pick unseen days")
        results = []
        for name, folder, m in (("learned", "puzzles", mind), ("frozen", "runs/frozen", Mind())):
            bus = self.bus(name)
            creator = Creator(bus, m, seed)
            results.append(
                [
                    self._sitting(bus, creator, f"final-{n}", day, folder, learn=False)
                    for n, day in enumerate(days, 1)
                ]
            )
        learned, frozen = results
        report.write_json(self.root / "runs/final.json", {"learned": learned, "frozen": frozen})
        (self.root / "comparison.md").write_text(report.comparison(learned, frozen))
        return learned, frozen

    def _sitting(
        self, bus: Bus, creator: Creator, id: str, day: str, folder: str, learn: bool
    ) -> dict:
        news = self.news.day(day)
        puzzle = creator.create(id, news, explore=learn)
        plays = play_all(bus, puzzle, news)
        entry = report.summary(puzzle, plays, solved_without_news(bus, puzzle))
        report.write_json(self.root / folder / f"{id}.json", report.puzzle_json(puzzle, plays))
        if learn:
            before = creator.mind
            coach = creator.learn(puzzle, plays)
            entry["change"] = report.change(before, creator.mind, coach)
        print(f"{id} ({day}): solved {entry['solved']}, {entry['in_target']}/3 in target")
        return entry


def load_env(path: Path = Path(".env")) -> None:
    for line in path.read_text().splitlines() if path.exists() else []:
        name, sep, value = line.partition("=")
        if sep and value.strip() and not name.strip().startswith("#"):
            os.environ.setdefault(name.strip(), value.strip())


def _workshop() -> Workshop:
    load_env()
    missing = [k for k in ("GROQ_API_KEY", "WORLDNEWS_API_KEY") if not os.environ.get(k)]
    if missing:
        raise SystemExit(f"Set {' and '.join(missing)} in .env (see .env.example)")
    return Workshop(
        Groq(os.environ["GROQ_API_KEY"], Path(".cache/llm")),
        WorldNews(os.environ["WORLDNEWS_API_KEY"], Path(".cache/news")),
    )


def _day(text: str) -> str:
    return date.fromisoformat(text).isoformat()


def main() -> None:
    parser = argparse.ArgumentParser(prog="crossloop", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    train = commands.add_parser("train", help="run all 5 self-improvement rounds")
    train.add_argument("--start", type=_day, required=True, help="first news day, YYYY-MM-DD")
    final = commands.add_parser("final", help="make the 3 puzzles to send, plus the baseline")
    final.add_argument("days", type=_day, nargs=3, help="three unseen news days")
    sim = commands.add_parser("bench", help="test the learner on simulated readers, no keys needed")
    sim.add_argument("--seeds", type=int, default=100)
    args = parser.parse_args()

    if args.command == "bench":
        print(json.dumps(bench.run(args.seeds), indent=2))
        return
    try:
        if args.command == "train":
            first = date.fromisoformat(args.start)
            _workshop().train([(first + timedelta(n)).isoformat() for n in range(ROUNDS)])
        else:
            _workshop().final(args.days)
            files = [f"puzzles/final-{n}.json" for n in (1, 2, 3)]
            sys.exit(subprocess.call([sys.executable, str(CHECKER), *files]))
    except (LLMError, NewsError, NoLayoutError) as e:
        raise SystemExit(f"Stopped: {e}") from e
