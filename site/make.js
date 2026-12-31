import { drawBoard, el, setLetter } from "./board.js";
import { runEngine, stopEngine } from "./engine.js";
import { addPuzzle } from "./play.js";
import { READERS } from "./readers.js";
import { isTape, playTape, saveTape, savedTapes, tapeLength, tapeName } from "./tapes.js";

const $ = (id) => document.getElementById(id);
const AGENTS = {
  scout: ["Scout", 50, 9, '<circle cx="11" cy="11" r="6"/><path d="M16 16l5 5"/>'],
  writer: ["Writer", 87, 38, '<path d="M4 20l1-4L16 5l3 3L8 19z"/>'],
  editor: ["Editor", 76, 90, '<path d="M5 12l5 5L20 7"/>'],
  player: ["Player", 24, 90, '<path d="M4 4h7v7H4zM13 13h7v7h-7zM13 4h7v7h-7z"/>'],
  coach: ["Coach", 13, 38, '<path d="M4 18l5-6 4 3 7-9M15 6h5v5"/>'],
};
let rounds = 0, saved;
let state = "idle"; // or "making", or "replaying"
let shelf = [], turn = 0; // `turn` tells an old replay that a newer one has begun

const day = (offset) => {
  const d = new Date(Date.now() + offset * 864e5);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

const DOING = {
  scout: "looking for good words", writer: "writing clues", editor: "checking the clues",
  player: "solving clues with no news, to spot giveaways", coach: "working out what to change",
};

// What each part of a puzzle is called, and which agent's messages belong to it.
const STEPS = { news: "News", words: "Words", clues: "Clues", grid: "Grid", play: "Play", learn: "Learn" };
const STEP_OF = { scout: "words", writer: "clues", editor: "clues", player: "play", coach: "learn" };
let practising = false, cells = {}, board = null, ticking;

function step(name) {
  const names = Object.keys(STEPS).filter((n) => practising || n !== "learn");
  const now = names.indexOf(name);
  $("steps").hidden = false;
  $("steps").replaceChildren(...names.map((n, i) =>
    el("li", { className: i < now || name === "done" ? "past" : i === now ? "current" : "", textContent: STEPS[n] })));
}

function status(text, seconds = 0) {
  clearInterval(ticking);
  $("status").textContent = seconds ? `${text} ${seconds} s` : text;
  if (seconds) ticking = setInterval(() => {
    seconds--;
    if (seconds > 0) $("status").textContent = `${text} ${seconds} s`;
    else status("Carrying on…");
  }, 1000);
}

function showGrid(rows, letters) {
  board = drawBoard(rows);
  if (letters) [...rows.join("")].forEach((x, i) => x !== "#" && setLetter(board.cells[i], x));
  $("centre").replaceChildren(board.board);
}

// Fills in what the current reader has solved so far.
function showSolved(solved) {
  const right = new Set(solved.flatMap((id) => cells[id] || []));
  board?.cells.forEach((c, i) => c.classList.toggle("right", right.has(i)));
}

function say(who, text, bad) {
  const li = el("li", { className: bad ? "bad" : "" }, el("b", { textContent: who }), text);
  $("talk").append(li);
  while ($("talk").children.length > 60) $("talk").firstChild.remove();
  $("talk").scrollTop = $("talk").scrollHeight;
}

function light(name) {
  for (const a of document.querySelectorAll(".agent")) a.classList.toggle("busy", a.dataset.name === name);
}

function pickRounds(n) {
  rounds = n;
  [...$("rounds").children].forEach((b, i) => b.setAttribute("aria-pressed", i === n));
  $("cost").textContent = `Makes about ${12 * (n + 1)} calls to the player’s model, the busiest one. Your limits are on Groq’s settings page.`;
}

function handle(e) {
  if (e.type === "loading") status("Getting the engine ready…");
  if (e.type === "ready") status("Engine ready");
  if (e.type === "stage") {
    $("stage").textContent = e.practice ? `Practising on ${e.day}. ${e.left} to go` : `Making the puzzle for ${e.day}`;
    practising = e.practice;
    step("news");
    light("");
    $("centre").replaceChildren();
    status("Reading the day’s news…");
    say("News", `Reading stories from ${e.day}`);
  }
  if (e.type === "wait") status("Groq asked for a short wait:", e.seconds);
  if (e.type === "search") {
    step("grid");
    light("");
    showGrid(e.grid, true);
    status(`Fitting the words together. ${e.tried} ${e.tried === 1 ? "grid" : "grids"} compared…`);
  }
  if (e.type === "notice") say("Retry", e.text);
  if (e.type === "grid") {
    cells = e.cells || {};
    showGrid(e.grid, false);
    say("Grid", "The words fit together");
  }
  if (e.type === "message") {
    light(e.agent);
    const name = e.who ? READERS[e.who]?.name : AGENTS[e.agent][0];
    step(STEP_OF[e.agent]);
    if (e.asking) status(e.who ? `${name} is thinking. ${e.text}` : `${name}: ${DOING[e.agent]}. ${e.text}`);
    else if (e.agent === "editor") status("Fitting the words together…");
    if (e.solved) showSolved(e.solved);
    if (!e.asking && e.text) say(name, e.text);
  }
  if (e.type === "puzzle") {
    const scores = e.puzzle.plays.map((p) => p.words_solved).join(", ");
    say("Result", `The readers solved ${scores} of 8`);
    addPuzzle(`${e.practice ? "Practice" : "Yours"}, ${e.puzzle.news_date}`, "", e.puzzle, !e.practice);
    if (!e.practice) {
      step("done");
      showGrid(e.puzzle.grid, true);
      offer(e.puzzle);
    }
  }
}

function offer(puzzle) {
  const file = URL.createObjectURL(new Blob([JSON.stringify(puzzle, null, 2)], { type: "application/json" }));
  $("made").replaceChildren(
    el("a", { className: "main", href: "#play", textContent: "Play it", style: "text-decoration:none;color:#fff" }),
    el("a", { className: "pill", href: file, download: `${puzzle.puzzle_id}.json`, textContent: "Save the file", style: "text-decoration:none" }));
}

// Keeps the phone awake, because a sleeping page stops the run.
async function stayAwake() {
  try {
    return await navigator.wakeLock.request("screen");
  } catch {
    return null;
  }
}

function settle(next) {
  state = next;
  $("make-go").textContent = next === "making" ? "Stop" : "Make a puzzle";
  $("make-go").disabled = next === "replaying";
  $("tape-play").textContent = next === "replaying" ? "Stop replay" : "Replay";
  $("tape-play").disabled = next === "making";
  $("studio").classList.toggle("live", next !== "idle");
  if (next === "idle") {
    light("");
    status("");
  }
}

function clearStudio() {
  $("talk").replaceChildren();
  $("made").replaceChildren();
  $("tape-note").hidden = true;
  $("steps").hidden = true;
  $("centre").replaceChildren();
  if (innerWidth < 860) $("studio").scrollIntoView({ behavior: "smooth" });
}

function listTapes(tapes) {
  shelf = tapes;
  $("tape").replaceChildren(...tapes.map((t, i) => el("option", { value: i, textContent: tapeName(t) })));
  for (const id of ["tape", "tape-play", "tape-save"]) $(id).hidden = !tapes.length;
  if (tapes.length) $("tape-help").textContent = "Same messages, same order, with the waiting cut out.";
}

function startTapes(shipped) {
  listTapes([...savedTapes(), ...shipped.filter(isTape)]);
  $("tape-play").onclick = async () => {
    if (state === "replaying") return settle("idle");
    const tape = shelf[$("tape").value];
    const mine = ++turn;
    settle("replaying");
    clearStudio();
    $("tape-note").textContent = `Recorded run. ${tapeName(tape)}, took ${tapeLength(tape)}. Waits are cut out.`;
    $("tape-note").hidden = false;
    const finished = await playTape(tape, handle, () => state !== "replaying" || mine !== turn);
    if (mine !== turn) return;
    if (finished) settle("idle");
    $("stage").textContent = finished ? "The puzzle from this run" : "Replay stopped";
  };
  $("tape-save").onclick = () => {
    const tape = shelf[$("tape").value];
    const href = URL.createObjectURL(new Blob([JSON.stringify(tape)], { type: "application/json" }));
    el("a", { href, download: `recording-${tape.made.slice(0, 10)}.json` }).click();
  };
  $("tape-load").querySelector("input").onchange = async (e) => {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    try {
      const tape = JSON.parse(await file.text());
      if (!isTape(tape)) throw new Error();
      saveTape(tape);
      listTapes([tape, ...shelf]);
    } catch {
      say("Replay", "That file is not a recorded run.", true);
    }
  };
}

export function startMake(mind, shipped = []) {
  saved = mind;
  if (mind) $("make-form").start.prepend(el("option", { value: "trained", textContent: "The trained puzzle maker", selected: true }));
  const spots = Object.values(AGENTS).map(([, x, y]) => `${x} ${y}`);
  $("agents").insertAdjacentHTML("afterbegin", `<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M${spots.join("L")}Z" fill="none" stroke="#fff" stroke-width="1.6" stroke-dasharray="1 4" stroke-linecap="round"/></svg>`);
  for (const [name, [title, left, top, icon]] of Object.entries(AGENTS)) {
    const box = el("div", { className: "agent", innerHTML: `<svg viewBox="0 0 24 24" aria-hidden="true">${icon}</svg>${title}` });
    box.dataset.name = name;
    box.style.left = `${left}%`;
    box.style.top = `${top}%`;
    $("agents").append(box);
  }
  $("rounds").append(...[0, 1, 2, 3, 4, 5].map((n) => el("button", { type: "button", textContent: n || "None", onclick: () => pickRounds(n) })));
  pickRounds(0);
  const form = $("make-form");
  form.day.max = day(0);
  form.day.min = day(-29);
  form.day.value = day(-1);
  startTapes(shipped);
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (state === "making") return stopEngine("make");
    const values = Object.fromEntries(new FormData(form));
    const articles = [];
    try {
      for (const f of form.file.files) articles.push(...JSON.parse(await f.text()));
    } catch {
      return say("News file", "That file could not be read. Use one saved by the command line.", true);
    }
    if (!values.news_key && !articles.length) {
      form.news_key.focus();
      return say("News", "Add a World News key, or load a news file.", true);
    }
    settle("making");
    clearStudio();
    const awake = await stayAwake();
    const events = [], start = Date.now();
    try {
      const { stopped } = await runEngine("make", {
        groq_key: values.groq_key.trim(), news_key: values.news_key.trim(), day: values.day,
        rounds, layouts: values.layouts, seed: values.seed || 0, articles,
        mind: values.start === "trained" ? saved : null,
      }, (e) => {
        events.push(e);
        handle(e);
      });
      $("stage").textContent = stopped ? "Stopped" : "Your puzzle is ready";
      if (!stopped) {
        const tape = {
          kind: "crossloop-recording", made: new Date(start).toISOString(),
          seconds: Math.round((Date.now() - start) / 1000), events,
        };
        const kept = saveTape(tape);
        listTapes([tape, ...shelf]);
        say("Replay", kept ? "This run is saved on this device" : "This browser could not keep the run. Save it as a file");
      }
    } catch (error) {
      $("stage").textContent = "It stopped early";
      say("Problem", error.message, true);
    }
    awake?.release();
    settle("idle");
  };
}
