# Decisions, failures and limits

## What failed

**The first grid search almost never worked.** Placing words at random filled all 8 slots on about
4% of tries. Eight words are tight on a 9×9 grid, and early words block later ones.
Backtracking raised the success rate but was slow. What helped most was two habits: start at an
edge, and prefer even rows and columns so parallel words keep a gap. Those gave about 2.5 times
more legal grids per second than the same search without them.

**Two news sources fell through.** The Guardian and The Hindu both looked ideal, but their pages
block automated access, so neither is used. World News API has full text, Indian
sources, date filters and a free plan. Its free history only goes back a month.

**The free LLM quota shaped the design.** Groq's free plan allowed about 100 requests a day per
model when this was built. One guess per request would need up to 24 player calls a puzzle, so the player
makes up to three guesses a turn. The work is also split across three models, since each has its
own quota.

**The client was more cautious than Groq.** The first version kept its own count of tokens per
minute and reserved the longest possible reply before each call. The first real run on the website
hit two pauses in a row of almost a minute each, mostly caused by that guess rather than by Groq. Now it sends straight away
and waits only when Groq says to, for the time Groq gives.

**A short word list froze the search.** The second real run ended up with only 12 usable words, and
few grids fit so short a list, so the search ran for minutes with nothing on screen. Now it settles
for the best grid found after 1,500 tries. The scout's words are also kept when it names the wrong
story or adds a possessive, two likely reasons for the short list. The page shows the search as it
happens.

**The first real puzzle passed the checker and was still not good.** All eight answers were names,
some of them first names. Two came from a murder story. Two clues named each other's answers. The
readers solved 4, 3 and 7. Now at least half the words should be ordinary ones, tragic stories are used only
if nothing else is left, and the planner refuses any grid where a clue names another answer.

## What was chosen, and what was rejected

| Chosen | Rejected | Why |
|---|---|---|
| Contextual bandit | Full reinforcement learning | Five rounds give at most 120 word results. A policy needs thousands. |
| Six-weight model | A richer model, or weights per reader | Too little data; it would fit noise. |
| Code for grids and scoring | An LLM drawing grids | Code is exact, fast and can search hundreds of options. |
| Learned numbers plus written lessons | Only rewriting the prompt | Numbers can be checked against results. A prompt cannot. |
| A different model as editor | The writer checking itself | A model tends to miss its own mistakes. |
| A small model as player | A large one | It should know less beyond the news it is shown. |
| A2A message format, in process | A2A over HTTP | One process needs no network. The format keeps a readable record. |
| Two clue styles | A 1 to 10 difficulty dial | Each extra level needs more data to learn. |

## Ideas worth a look

- **It predicts before it plays.** Each puzzle carries the creator's expected score per reader. If
  it is really learning, the error should shrink over the rounds.
- **Giving up is modelled exactly.** Three misses in a row ends the sports fan's game, so order
  matters. The planner works out the full spread of scores, not just the average. A test checks
  it against every possible sequence of hits and misses.
- **Words nobody reached are not counted as hard.** After a reader gives up, the remaining words
  teach nothing about difficulty, so the learner skips them.
- **A no-news check.** After each puzzle the player model tries the clues with no news at all.
  Anything it solves came from the clue or its training. This is logged and never used to learn.

## Does the learning work?

In simulation, yes. `crossloop bench` uses readers with hidden preferences and no LLM. Over 200
simulated readers, 5 training rounds and 3 unseen days each:

| Creator | Readers landing on 5 or 6 |
|---|---|
| Never learns | 35.5% |
| After 5 rounds | 48.5% |
| Already knows the hidden preferences | 50.9% |

The gain is 13.0 points (95% interval ± 3.4). Average prediction error fell from 1.30 words in
round 1 to 1.07 in round 5, though round 2 was slightly worse than round 1. Even perfect knowledge
only reaches about 51%, because each simulated answer is partly luck.

The simulated readers follow the same kind of rule the learner assumes, so this shows the method
works when its assumptions hold. It does not show that it works on the LLM player or on people.
For the LLM player, see `comparison.md` after a real run. Three days and nine scores are few, so a
small difference there could be chance.

## Where the player is unlike a real person

- It remembers every line it read. People skim and forget.
- It never gets bored or enjoys a joke, so it cannot say whether a puzzle is fun.
- It may know things from training that its reader would not. The no-news check measures this.
- It gets one attempt per word. People go back and fix mistakes.
- Language models are weak at counting letters. Guesses that do not fit count as blanks, which
  makes the player a little worse than its knowledge.

## Known limits

- Stories are cut to about 170 words to fit the free quota. Clues use the same cut text, so no
  reader is asked about something that was trimmed away.
- "In a headline" is an exact word match. A headline that says the same thing in other words is
  counted as not giving the answer.
- The written lessons are not tested separately from the learned weights, so their own effect is
  unknown.
