# crossloop

News crosswords that learn from how they are played.

One agent turns a day of Indian news into a 9×9 crossword. Another plays it as three
readers: a sports fan, an entertainment fan and a current affairs fan. After each round the
creator updates itself from the plays alone, aiming for every reader to solve 5 or 6 of 8 words.

**[Play it in your browser](https://ayushsshukla.github.io/dubdub-task/)**: solve a puzzle, watch the
three readers play it, see the learning happen round by round, or make a new one with your own keys.

## Run it

Needs [uv](https://docs.astral.sh/uv/) and two free keys, from
[Groq](https://console.groq.com/keys) and [World News API](https://worldnewsapi.com).

```sh
uv sync
cp .env.example .env      # then add the two keys

uv run crossloop train --start 2026-12-26                    # all 5 rounds, one command
uv run crossloop final 2026-12-31 2027-01-01 2027-01-02      # 3 unseen days, plus a baseline
```

| Output | What it is |
|---|---|
| `improvement_log.md` | One entry per round: words solved, what changed |
| `puzzles/final-1.json` to `final-3.json` | The finished puzzles, checked with `starter/check_puzzle.py` |
| `comparison.md` | The learned creator against one that never learned, on the same days |
| `runs/` | Every round's puzzle, and the creator's saved state |

Groq's free plan is slow and small, so expect several minutes a puzzle. If the daily limit
runs out, run the same command later: finished calls are cached and are not repeated.

No keys? These need none:

```sh
uv run pytest             # the whole loop, with stand-ins for the LLM and the news
uv run crossloop bench    # the learner against 100 simulated readers (several minutes)
```

## How it works

```
              ┌──────────────── creator ─────────────────┐
 day's news → scout → writer ⇄ editor → planner → puzzle │→ table ⇄ player (×3 readers)
              │          ↑                 ↑             │            │
              │       lessons       difficulty model     │            │
              │          └── coach ←───────┴─────────────┼── plays ───┘
              └──────────────────────────────────────────┘
```

**LLM agents do the language.** The scout picks words, the writer writes a direct and a tricky
clue for each, the editor sends bad ones back, the player plays, and the coach turns misses into
lessons for the writer.

**Plain code does the rest.** Grid search, scoring, the rules of play and the learning are
ordinary code, because they need to be exact and explainable.

**The learning** is a contextual bandit. A Bayesian logistic regression with six weights predicts
each reader's chance of solving a word: is it their topic, is it in a headline, is the clue
tricky, how many letters cross, how long is it. Each training round samples one plausible belief
(Thompson sampling), and the planner builds the puzzle most likely to land all three readers on
5 or 6. It writes down its prediction before anyone plays, so the log shows whether it is
really learning.

**The player** is a ReAct loop: see the board, think, fill in up to three words, see which were
right, repeat. It keeps no memory and never receives an answer or a story its reader would not
have read. A test checks every message for this.

**Agents talk in [A2A](https://a2a-protocol.org) 1.0 messages** over an in-process bus. They share
one process, so there is no network layer. The tests parse the messages and agent cards with the
official A2A SDK.

## Layout

| Path | Job |
|---|---|
| `domain.py`, `game.py` | Types and the rules of play |
| `grid.py`, `planner.py` | Building grids and choosing the best one |
| `difficulty.py`, `learner.py` | What the creator believes, and how plays change it |
| `agents/`, `bus.py` | The five LLM agents and how they talk |
| `creator.py`, `table.py` | The two sides: making puzzles and playing them |
| `llm.py`, `news.py` | Groq and World News API |
| `bench.py` | Simulated readers |
| `web.py`, `site/` | The website. It runs this same Python code in the browser |

To see the site locally: `python3 site/build.py && python3 -m http.server -d dist`. Puzzles from
`crossloop final` appear on it once they are committed and pushed.

A run made on the site is recorded and can be replayed without the waiting. To ship a recording with
the site, save it as a file and put it in `recordings/`.

[docs/decisions.md](docs/decisions.md) covers what was tried, what failed and what is still weak.
News by [World News API](https://worldnewsapi.com).
