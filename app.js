import { stopEngine } from "./engine.js";
import { startLearn } from "./learn.js";
import { startMake } from "./make.js";
import { addPuzzle, startPlay } from "./play.js";

const views = ["play", "learn", "make"];
function show() {
  const view = views.includes(location.hash.slice(1)) ? location.hash.slice(1) : "play";
  for (const v of views) document.getElementById(v).hidden = v !== view;
  for (const a of document.querySelectorAll("nav a")) {
    if (a.hash === `#${view}`) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  scrollTo(0, 0);
}
addEventListener("hashchange", show);
addEventListener("pagehide", stopEngine);
show();
startPlay();
startLearn();
const shelf = await (await fetch("data.json")).json();
for (const { title, note, puzzle } of shelf.puzzles) addPuzzle(title, note, puzzle);
startMake(shelf.mind);
