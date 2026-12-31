import { el } from "./board.js";
import { runEngine, stopEngine } from "./engine.js";
import { addPuzzle } from "./play.js";
import { READERS } from "./readers.js";

const $ = (id) => document.getElementById(id);
const AGENTS = {
  scout: ["Scout", 50, 14, '<circle cx="11" cy="11" r="6"/><path d="M16 16l5 5"/>'],
  writer: ["Writer", 85, 40, '<path d="M4 20l1-4L16 5l3 3L8 19z"/>'],
  editor: ["Editor", 72, 84, '<path d="M5 12l5 5L20 7"/>'],
  player: ["Player", 28, 84, '<path d="M4 4h7v7H4zM13 13h7v7h-7zM13 4h7v7h-7z"/>'],
  coach: ["Coach", 15, 40, '<path d="M4 18l5-6 4 3 7-9M15 6h5v5"/>'],
};
let rounds = 0, saved;

const day = (offset) => {
  const d = new Date(Date.now() + offset * 864e5);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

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
  if (e.type === "loading") $("stage").textContent = "Getting the engine ready…";
  if (e.type === "stage") {
    $("stage").textContent = e.practice ? `Practising on ${e.day}. ${e.left} to go` : `Making the puzzle for ${e.day}`;
    say("News", `Reading stories from ${e.day}`);
  }
  if (e.type === "wait") say("Pause", `Groq asked us to wait ${e.seconds} seconds`);
  if (e.type === "notice") say("Retry", e.text);
  if (e.type === "grid") light("");
  if (e.type === "message") {
    light(e.agent);
    const name = e.who ? READERS[e.who]?.name : AGENTS[e.agent][0];
    if (!e.asking && e.text) say(name, e.text);
  }
  if (e.type === "puzzle") {
    const scores = e.puzzle.plays.map((p) => p.words_solved).join(", ");
    say("Result", `The readers solved ${scores} of 8`);
    addPuzzle(`${e.practice ? "Practice" : "Yours"}, ${e.puzzle.news_date}`, "", e.puzzle, !e.practice);
    if (!e.practice) offer(e.puzzle);
  }
}

function offer(puzzle) {
  const file = URL.createObjectURL(new Blob([JSON.stringify(puzzle, null, 2)], { type: "application/json" }));
  $("made").replaceChildren(
    el("a", { className: "main", href: "#play", textContent: "Play it", style: "text-decoration:none;color:#fff" }),
    el("a", { className: "pill", href: file, download: `${puzzle.puzzle_id}.json`, textContent: "Save the file", style: "text-decoration:none" }));
}

export function startMake(mind) {
  saved = mind;
  if (mind) $("make-form").start.prepend(el("option", { value: "trained", textContent: "The trained puzzle maker", selected: true }));
  const spots = Object.values(AGENTS).map(([, x, y]) => `${x * 1.5} ${y}`);
  $("agents").innerHTML = `<svg viewBox="0 0 150 100" aria-hidden="true"><path d="M${spots.join("L")}Z" fill="none" stroke="#fff" stroke-width="1.6" stroke-dasharray="1 4" stroke-linecap="round"/></svg>`;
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
  let running = false;
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (running) return stopEngine();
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
    running = true;
    $("make-go").textContent = "Stop";
    $("talk").replaceChildren();
    $("made").replaceChildren();
    if (innerWidth < 860) $("studio").scrollIntoView({ behavior: "smooth" });
    try {
      const { stopped } = await runEngine("make", {
        groq_key: values.groq_key.trim(), news_key: values.news_key.trim(), day: values.day,
        rounds, layouts: values.layouts, seed: values.seed || 0, articles,
        mind: values.start === "trained" ? saved : null,
      }, handle);
      $("stage").textContent = stopped ? "Stopped" : "Your puzzle is ready";
    } catch (error) {
      $("stage").textContent = "It stopped early";
      say("Problem", error.message, true);
    }
    light("");
    running = false;
    $("make-go").textContent = "Make a puzzle";
  };
}
