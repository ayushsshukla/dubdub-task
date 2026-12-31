"""The five language agents. Each one has a single job and is reached only via the bus."""

from ..bus import Bus
from ..llm import LLM
from .coach import Coach
from .editor import Editor
from .player import Player
from .scout import Scout
from .writer import Writer


def register_all(bus: Bus, llm: LLM) -> None:
    for agent in (Scout(llm), Writer(llm), Editor(llm), Player(llm), Coach(llm)):
        bus.register(*agent.skills())
