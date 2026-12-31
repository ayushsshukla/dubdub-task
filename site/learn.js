import { drawBoard, el, setLetter } from "./board.js";
import { runEngine, stopEngine } from "./engine.js";
import { READERS, disc, label } from "./readers.js";

const $ = (id) => document.getElementById(id);
const NAMES = {
  own_topic: "Their own topic", in_headline: "In a headline", tricky_clue: "Tricky clue",
  crossings: "Shared letters", length: "Longer word",
};
const W = 440, H = 250, LEFT = 26, TOP = 10, FLOOR = 214;
const ids = Object.keys(READERS);
const x = (round, total, i) => LEFT + ((round - 0.5) / total) * (W - LEFT) + (i - 1) * Math.min(20, (W / total) * 0.31);
const y = (solved) => FLOOR - (solved / 8) * (FLOOR - TOP);

function chart(rounds, total) {
  const size = Math.min(24, (W / total) * 0.36);
  const lines = ids.map((id, i) => {
    const path = rounds.map((r, n) => `${n ? "L" : "M"}${x(n + 1, total, i)} ${y(r.solved[id])}`).join("");
    const ink = id === "sports_fan" ? "#8fc1df" : READERS[id].color;
    return `<path d="${path}" fill="none" stroke="${ink}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round" opacity=".55"/>`;
  });
  const dots = rounds.flatMap((r, n) => ids.map((id, i) =>
    `<g class="${n === rounds.length - 1 ? "newest" : ""}" transform="translate(${x(n + 1, total, i)} ${y(r.solved[id])})"><g transform="scale(${size / 24}) translate(-12 -12)">${disc(READERS[id])}</g></g>`));
  const every = total > 10 ? 2 : 1;
  return `<svg viewBox="0 0 ${W} ${H}">
    <rect x="${LEFT}" y="${y(6.5)}" width="${W - LEFT}" height="${y(4.5) - y(6.5)}" rx="14" fill="#fdf0d0"/>
    ${[0, 2, 4, 6, 8].map((n) => `<text x="0" y="${y(n) + 4}">${n}</text>`).join("")}
    ${Array.from({ length: total }, (_, n) => n % every ? "" : `<text x="${x(n + 1, total, 1)}" y="${H - 8}" text-anchor="middle">${n + 1}</text>`).join("")}
    ${lines.join("")}${dots.join("")}</svg>`;
}

// The newest tokens hop over from where they stood last round.
function hop(rounds, total) {
  const last = rounds.length;
  if (last < 2 || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  document.querySelectorAll("#chart .newest").forEach((g, i) => {
    const spot = (n) => [x(n, total, i), y(rounds[n - 1].solved[ids[i]])];
    const [[x0, y0], [x1, y1]] = [spot(last - 1), spot(last)];
    const at = (px, py) => ({ transform: `translate(${px}px, ${py}px)` });
    g.animate([at(x0, y0), at((x0 + x1) / 2, Math.min(y0, y1) - 26), at(x1, y1)], { duration: 450, easing: "ease-in-out" });
  });
}

export function drawBeliefs(box, beliefs) {
  const place = (v) => 50 + Math.max(-1, Math.min(1, v / 4)) * 50;
  box.replaceChildren(...beliefs.filter((b) => NAMES[b.name]).map(({ name, mean, spread }) => {
    const span = (a, b) => `left:${Math.min(place(a), place(b))}%;width:${Math.abs(place(a) - place(b))}%`;
    return el("div", { className: "belief", innerHTML:
      `<span>${NAMES[name]}</span><div class="track"><i style="${span(mean - spread, mean + spread)}"></i><b style="${span(0, mean)}"></b></div>` });
  }));
}

export function drawGrid(box, rows) {
  const { board, cells } = drawBoard(rows);
  [...rows.join("")].forEach((letter, i) => letter !== "#" && setLetter(cells[i], letter));
  box.replaceChildren(board);
}

const inBand = (solved) => ids.filter((id) => solved[id] === 5 || solved[id] === 6).length;

export function startLearn() {
  const blank = Object.keys(NAMES).map((name) => ({ name, mean: 0, spread: 1.5 }));
  const empty = Array(9).fill("#########");
  $("chart").innerHTML = chart([], 8);
  $("legend").innerHTML = ids.map(label).join("");
  drawBeliefs($("beliefs"), blank);
  drawGrid($("mini"), empty);
  let running = false;
  $("learn-go").onclick = async () => {
    if (running) return stopEngine("simulate");
    const form = $("learn-options");
    if (!form.reportValidity()) return;
    const options = Object.fromEntries(new FormData(form));
    const total = +options.rounds, rounds = [];
    running = true;
    $("learn-go").textContent = "Stop";
    $("chart").innerHTML = chart([], total);
    drawBeliefs($("beliefs"), blank);
    try {
      await runEngine("simulate", options, (e) => {
        if (e.type === "loading") $("score").textContent = "Getting the engine ready. The first time takes a few seconds.";
        if (e.type === "ready") $("score").textContent = "Making the first puzzle…";
        if (e.type !== "round") return;
        rounds.push(e);
        $("chart").innerHTML = chart(rounds, total);
        hop(rounds, total);
        drawBeliefs($("beliefs"), e.beliefs);
        drawGrid($("mini"), e.grid);
        $("mini-title").textContent = `Its grid for round ${e.round}`;
        $("score").textContent = `Round ${e.round}: ${inBand(e.solved)} of 3 readers solved 5 or 6 words.`;
      });
      if (rounds.length) {
        const sum = (key) => rounds.reduce((n, r) => n + inBand(r[key]), 0);
        $("score").textContent = `On target ${sum("solved")} times out of ${rounds.length * 3}. A maker that never learns managed ${sum("frozen")} on the same news. One run is partly luck, so try other shuffle numbers.`;
      }
    } catch (error) {
      $("score").textContent = error.message;
    }
    running = false;
    $("learn-go").textContent = "Run it again";
  };
}
