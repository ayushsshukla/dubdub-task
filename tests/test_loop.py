"""The whole assignment, end to end, with fakes for the network."""

import importlib.util
import json
from pathlib import Path

import pytest
from a2a.types import a2a_pb2
from fakes import FakeLLM, FakeNews
from google.protobuf import json_format

from crossloop.cli import Workshop
from crossloop.creator import Mind, gives_away
from crossloop.domain import PERSONAS

STARTER = Path(__file__).parent.parent / "starter"
TRAIN = [f"2026-12-{d}" for d in range(26, 31)]
UNSEEN = ["2026-12-31", "2027-01-01", "2027-01-02"]


def official_check(path):
    spec = importlib.util.spec_from_file_location("check_puzzle", STARTER / "check_puzzle.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.check(json.loads(path.read_text()))


@pytest.fixture(scope="module")
def finished(tmp_path_factory):
    root = tmp_path_factory.mktemp("run")
    llm = FakeLLM()
    shop = Workshop(llm, FakeNews(), root)
    entries = shop.train(TRAIN)
    learned, frozen = shop.final(UNSEEN)
    return root, llm, entries, learned, frozen


def messages(root, name):
    lines = (root / f".cache/transcripts/{name}.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def test_every_puzzle_passes_dubdubs_checker(finished):
    root = finished[0]
    files = [
        *root.glob("runs/train/*.json"),
        *root.glob("puzzles/*.json"),
        *root.glob("runs/frozen/*.json"),
    ]
    assert len(files) == 5 + 3 + 3
    assert {f.name: official_check(f) for f in files} == {f.name: [] for f in files}


def test_player_messages_never_contain_answers_or_other_topics_stories(finished):
    root = finished[0]
    news = FakeNews()
    dates = dict(zip([f"round-{n}" for n in range(1, 6)], TRAIN, strict=True))
    topic = {u.name: u.topic for u in PERSONAS}
    seen = 0
    for m in messages(root, "train"):
        if m["metadata"]["skill"] != "take_turn" or m["role"] != "ROLE_USER":
            continue
        seen += 1
        data = m["parts"][0]["data"]
        assert set(data) == {"reader", "reading", "so_far", "open"}
        assert all(set(w) == {"word", "clue", "letters"} for w in data["open"])
        assert all(set(g) == {"word", "guess", "result"} for g in data["so_far"])
        stories = {s["story"] for s in data["reading"]["read_in_full"]}
        for a in news.day(dates[m["contextId"].split("/")[0]]):
            assert (a.text in stories) == (a.topic == topic[data["reader"]])
    assert seen >= 15


def test_messages_and_cards_parse_with_the_official_a2a_sdk(finished):
    root = finished[0]
    for m in messages(root, "train"):
        json_format.ParseDict(m, a2a_pb2.Message())
    cards = json.loads((root / "runs/agent_cards.json").read_text())
    assert {c["name"] for c in cards} == {"scout", "writer", "editor", "player", "coach"}
    for card in cards:
        json_format.ParseDict(card, a2a_pb2.AgentCard())


def test_creator_learns_during_training_and_stays_fixed_after(finished):
    root, _, entries, learned, _ = finished
    mind = Mind.load(root / "runs/creator.json")
    assert list(mind.seen) == TRAIN
    assert mind.lessons == ("Lesson 1", "Lesson 2", "Lesson 3", "Lesson 4", "Lesson 5")
    for before, after in zip(entries, entries[1:], strict=False):
        assert before["change"]["difficulty_after"] == after["change"]["difficulty_before"]
    assert all("change" not in e for e in learned)
    log = (root / "improvement_log.md").read_text()
    assert log.count("## Round") == 5


def test_rejected_clues_go_back_to_the_writer(finished):
    writer_calls = [json.loads(user) for name, _, user in finished[1].calls if name == "Clues"]
    revisions = [a for call in writer_calls for a in call["answers"] if "problems" in a]
    assert any("gives the answer away" in p for a in revisions for p in a["problems"])
    assert any("too vague" in p for a in revisions for p in a["problems"])


def test_scout_cannot_invent_words(finished):
    assert not any("INVENTED" in user for name, _, user in finished[1].calls if name == "Clues")


def test_final_refuses_days_it_trained_on(finished):
    with pytest.raises(SystemExit, match="already trained"):
        Workshop(FakeLLM(), FakeNews(), finished[0]).final([TRAIN[0], *UNSEEN[:2]])


@pytest.mark.parametrize(
    "answer, clue, expected",
    [
        ("WICKET", "It fell on the last ball", False),
        ("WICKET", "Two wickets fell", True),
        ("ART", "He was smart about it", True),  # dubdub's checker rejects this too
        ("MINISTER", "Head of a ministry", True),
        ("CAR", "Carnival ride", True),
    ],
)
def test_gives_away(answer, clue, expected):
    assert gives_away(answer, clue) is expected
