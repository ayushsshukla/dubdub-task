import { cellsOf, drawBoard, el, setLetter } from "./board.js";
import { READERS, label, token } from "./readers.js";
import { paintSky } from "./sky.js";

const $ = (id) => document.getElementById(id);
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
const nice = (day) =>
  new Date(`${day}T00:00`).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });

const shelf = [];
let puzzle, words, cells, letters, shown, current, at, finished, replaying = 0;

export function addPuzzle(title, note, data, open = false) {
  const same = shelf.findIndex((x) => x.title === title && JSON.stringify(x.data) === JSON.stringify(data));
  if (same >= 0) {
    if (open) {
      $("puzzles").value = same;
      load(same);
    }
    return;
  }
  shelf.push({ title, note, data });
  $("puzzles").append(el("option", { value: shelf.length - 1, textContent: title }));
  if (open || shelf.length === 1) {
    $("puzzles").value = shelf.length - 1;
    load(shelf.length - 1);
  }
}

function load(index) {
  stopReplay();
  const { data, note } = shelf[index];
  puzzle = data;
  words = data.words.map((w) => ({ ...w, cells: cellsOf(w) }));
  letters = {};
  shown = new Set();
  finished = false;
  $("done").hidden = true;
  $("note").textContent = note || `News from ${nice(data.news_date)}`;
  paintSky($("sky"), data.puzzle_id + data.news_date);
  build();
  drawClues();
  select(words[0]);
}

function build() {
  const numbers = Object.fromEntries(words.map((w) => [w.cells[0], parseInt(w.id)]));
  const drawn = drawBoard(puzzle.grid, { numbers, onTap: tap });
  cells = drawn.cells;
  $("board").replaceChildren(drawn.board);
}

function drawClues() {
  const list = $("clues");
  list.replaceChildren();
  for (const direction of ["across", "down"]) {
    list.append(el("h2", { textContent: direction === "across" ? "Across" : "Down" }));
    for (const w of words.filter((x) => x.direction === direction)) {
      w.button = el("button", { className: "clue", type: "button", onclick: () => !replaying && select(w) },
        el("b", { textContent: parseInt(w.id) }),
        el("span", { textContent: `${w.clue} (${w.answer.length})` }));
      list.append(w.button);
    }
  }
}

function select(word, cell) {
  current = word;
  const gap = word.cells.findIndex((c) => !letters[c]);
  at = cell === undefined ? Math.max(gap, 0) : word.cells.indexOf(cell);
  paint();
}

function tap(i) {
  if (replaying) return;
  const here = words.filter((w) => w.cells.includes(i));
  const again = current.cells[at] === i && here.length > 1;
  const pick = again ? here.find((w) => w !== current) : here.find((w) => w === current) || here[0];
  select(pick, i);
}

const isRight = (w) => [...w.answer].every((letter, i) => letters[w.cells[i]] === letter);

function paint() {
  cells.forEach((c, i) => {
    c.classList.toggle("word", !finished && current.cells.includes(i));
    c.classList.toggle("now", !finished && current.cells[at] === i);
    if (c.classList.contains("on")) setLetter(c, letters[i] || "");
  });
  for (const w of words) {
    w.button.classList.toggle("word", w === current && !finished);
    w.button.classList.toggle("solved", w.cells.every((c) => cells[c].classList.contains("right")));
  }
  $("clue").textContent = `${current.clue} (${current.answer.length})`;
}

function type(letter) {
  if (finished || replaying) return;
  const cell = current.cells[at];
  if (!cells[cell].classList.contains("right")) {
    letters[cell] = letter;
    cells[cell].classList.remove("wrong");
  }
  if (at < current.cells.length - 1) at++;
  paint();
  if (Object.keys(letters).length === new Set(words.flatMap((w) => w.cells)).size) check();
}

function erase() {
  if (finished || replaying) return;
  if (!letters[current.cells[at]] && at > 0) at--;
  const cell = current.cells[at];
  if (!cells[cell].classList.contains("right")) {
    delete letters[cell];
    cells[cell].classList.remove("wrong");
  }
  paint();
}

function step(by) {
  if (!replaying) select(words[(words.indexOf(current) + by + words.length) % words.length]);
}

function check() {
  for (const w of words) {
    if (isRight(w)) w.cells.forEach((c) => (cells[c].classList.remove("wrong"), cells[c].classList.add("right")));
  }
  for (const w of words) {
    w.cells.forEach((c, i) => {
      if (letters[c] && letters[c] !== w.answer[i]) cells[c].classList.add("wrong");
    });
  }
  if (words.every(isRight)) finish();
  paint();
}

function finish() {
  finished = true;
  const yours = words.length - shown.size;
  const list = el("ul");
  for (const p of puzzle.plays) {
    const li = el("li", { innerHTML: label(p.persona) });
    li.append(el("b", { textContent: `${p.words_solved} of 8` }));
    list.append(li);
  }
  $("done").replaceChildren(
    el("h2", { textContent: shown.size ? `Finished. You solved ${yours} of 8.` : "You solved all 8!" }),
    el("p", { textContent: "Here is how the three readers did:" }), list);
  $("done").hidden = false;
  $("done").scrollIntoView({ behavior: "smooth", block: "nearest" });
}

function reveal() {
  if (finished) return;
  if (!isRight(current)) shown.add(current.id);
  current.cells.forEach((c, i) => (letters[c] = current.answer[i]));
  check();
}

// Replay: one reader's attempts, in the order they made them.
let speed = 1, paused = false, person;

function stopReplay() {
  replaying = 0;
  $("cluebar").classList.remove("quiet");
  $("replay").hidden = true;
  for (const id of ["keys", "help"]) $(id).hidden = false;
}

function startReplay() {
  if (replaying) return;
  $("cluebar").classList.add("quiet");
  for (const w of words) w.button.classList.remove("word");
  $("replay").hidden = false;
  $("done").hidden = true;
  for (const id of ["keys", "help"]) $(id).hidden = true;
  $("who").replaceChildren(...puzzle.plays.map((p) => {
    const b = el("button", { type: "button", innerHTML: `${token(p.persona)}<span>${READERS[p.persona].name}</span>` });
    b.onclick = () => replay(p);
    b.dataset.id = p.persona;
    return b;
  }));
  replay(puzzle.plays[0]);
}

let session = 0;
async function replay(play) {
  const mine = (replaying = ++session);
  person = play;
  paused = false;
  $("run").textContent = "Pause";
  for (const b of $("who").children) b.setAttribute("aria-pressed", b.dataset.id === play.persona);
  $("moves").replaceChildren();
  build();
  const pause = async (ms) => {
    await wait(ms / speed);
    while (paused && mine === replaying) await wait(80);
    return mine === replaying;
  };
  for (const { word: id, guess } of play.attempts) {
    const word = words.find((w) => w.id === id);
    $("clue").textContent = `${word.clue} (${word.answer.length})`;
    cells.forEach((c, i) => c.classList.toggle("word", word.cells.includes(i)));
    if (!(await pause(700))) return;
    const right = guess === word.answer;
    const fresh = word.cells.filter((c) => !cells[c].classList.contains("right"));
    for (const [i, c] of word.cells.entries()) {
      if (guess[i]) setLetter(cells[c], guess[i]);
      if (guess && !(await pause(70))) return;
    }
    word.cells.forEach((c) => cells[c].classList.add(right ? "right" : "wrong"));
    $("moves").append(el("li", { className: right ? "right" : guess ? "wrong" : "", textContent: guess || "No idea" }));
    if (!(await pause(800))) return;
    if (!right) {
      word.cells.forEach((c) => cells[c].classList.remove("wrong"));
      fresh.forEach((c) => setLetter(cells[c], ""));
    }
  }
  cells.forEach((c) => c.classList.remove("word"));
  $("clue").textContent = `${READERS[play.persona].name}: ${play.words_solved} of 8${play.gave_up ? ", then gave up" : ""}`;
  $("run").textContent = "Play again";
}

function resume() {
  const mark = new Set(words.filter((w) => isRight(w)).flatMap((w) => w.cells));
  stopReplay();
  build();
  mark.forEach((c) => cells[c].classList.add("right"));
  if (finished) $("done").hidden = false;
  paint();
}

export function startPlay() {
  for (const row of ["QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM<"]) {
    $("keys").append(el("div", {}, ...[...row].map((k) => {
      const back = k === "<";
      const key = el("button", { type: "button", className: back ? "key wide" : "key", onclick: () => (back ? erase() : type(k)) });
      if (back) {
        key.innerHTML = '<svg viewBox="0 0 24 24"><path d="M9 5h11v14H9l-6-7zM12 9.5l5 5M17 9.5l-5 5"/></svg>';
        key.setAttribute("aria-label", "Delete");
      } else key.textContent = k;
      return key;
    })));
  }
  $("puzzles").onchange = (e) => load(+e.target.value);
  $("prev").onclick = () => step(-1);
  $("next").onclick = () => step(1);
  $("check").onclick = check;
  $("reveal").onclick = reveal;
  $("clear").onclick = () => load(+$("puzzles").value);
  $("watch").onclick = startReplay;
  $("back").onclick = resume;
  $("speed").onclick = () => {
    speed = speed === 1 ? 3 : 1;
    $("speed").textContent = speed === 1 ? "Faster" : "Slower";
  };
  $("run").onclick = () => {
    if ($("run").textContent === "Play again") return replay(person);
    paused = !paused;
    $("run").textContent = paused ? "Carry on" : "Pause";
  };
  document.addEventListener("keydown", (e) => {
    if ($("play").hidden || replaying || e.ctrlKey || e.metaKey || e.altKey) return;
    if (/^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
    const move = { ArrowRight: ["across", 1], ArrowLeft: ["across", -1], ArrowDown: ["down", 9], ArrowUp: ["down", -9] }[e.key];
    if (/^[a-z]$/i.test(e.key)) type(e.key.toUpperCase());
    else if (e.key === "Backspace") erase();
    else if (move) {
      const target = current.cells[at] + move[1];
      const word = words.find((w) => w.direction === move[0] && w.cells.includes(target))
        || words.find((w) => w.cells.includes(target));
      if (word) select(word, target);
    } else return;
    e.preventDefault();
  });
}
